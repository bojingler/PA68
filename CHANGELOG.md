# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2026-12-19

- **X233**: a durable C callback (`NEST PA68 "callback"`) that an input of the interpreting session (`pa68i`, both
  stages) made and C called during a later input was given its arguments, and gave its result, in another mode where
  an input between had declared a `MODE` (the argument came as 0, a name C gives as NIL, a structure as none, and its
  pending value went unwritten): the reference interpreter's table of trampolines is the process's and kept the mode
  as a number of the run that made it, and a later input's mode declarations come before the earlier inputs'
  declarer modes in a later run's table. The entry names its run now, and a later run reads the mode as the mode of
  its own table that is that mode, as for a united value (X128). The compiled sessions were right.
  `tests/ffi/sessions/durable_*.in`, `tests/repl/durable_qsort.in`; the C objects' table, the process's too, holds no
  mode (`tests/ffi/sessions/objects_modes_later.in`, the control).
- **X232**: a formula of a `SHORT REAL` or `SHORT COMPL` with a `SHORT INT`, its assigning form and `/` of two `SHORT
  INT`s widen the integer to binary32 first, as the Report writes it and Foundation §9.1 (Amendment 5, D125) asks where
  widening is total: `SHORT 1.0 + SHORT 16777217` is 16777216 and `SHORT 16777216.0 = SHORT 16777217` is TRUE on every
  engine, the device's text included (the integer went into binary64 exactly, 16777218 and FALSE). FP8 and FP4 keep the
  integer at its exact value. The tests of Foundation §10.3 at every size, Foundation §9.1's example block among them,
  against an exact model: `tests/run/short_mixed_real.a68` and seven more.
- **X230d**: the reference interpreters take an integer into a real once, as the other engines do: a 128-bit
  integer's limbs were summed from the low end with a rounding at each (the second stage widened 2^127 - 2^62 - 1 to
  2^127, the first stage 0x7ffffffffffffdffffffffffffffffff to 2^127 in binary64) and are now rounded once from the
  top with a sticky bit; `/` of two `LONG INT`s failed "real division by zero" where the divisor's low 64 bits were
  zero; and the second stage compared a `REAL` or `COMPL` with an `INT` beyond 2^53 held exactly (RR 10.2.3.5.c, d
  widen it first). Foundation Amendment 5 is taken in (D125: §9.1, operators that widen an integral operand; the
  manifest's entries in §2.3, §6, §7, §9 and §12): the Report's widening at `SHORT`, the plain size and `LONG`, the
  exact integer at FP8 and FP4; at `SHORT` the engines still take the integer exactly (X232). The review of X230: F1,
  O1, O2. `tests/run/long_int_widen.a68`, `long_int_divide.a68`, `real_int_compare.a68` on every engine.
- **X230c**: a signalling NaN stays one where no operation touches it and is quieted where a conversion does, on
  every compiled engine (spec/manifest.md 9): natively `I` and `+*` of two `SHORT REAL`s and the monadic `-` and
  `CONJ` of a `SHORT COMPL` quieted it (a way through a double; they move the floats and flip their sign bits now),
  and through C `SHORTEN LENG` of a real kept it (the C compiler took the two conversions for none; a `LENG` between
  two formats hands its value through an empty `asm` statement). `I` is the display `(a, b)` (RR 10.2.3.4.s): its
  parts are its operands (the review of X228, O3). `tests/fp/compl_signalling.a68` (expected bits from the rule) on
  the compiled engines; `tests/run/fail_compl_short_neg_nan.a68` and `fail_compl_short_conj_nan.a68` hold the real
  check's failures.
- **X230b**: through C an integer of a `LONG` size is taken into the x87 format wherever it meets a `LONG` real or
  complex number: in `I` and `+*` of two `LONG INT`s or `LONG LONG INT`s, the comparisons of a `LONG REAL` with a
  `LONG INT` and the assigning forms with one it went through binary64 (2^64 + 2048 became 2^64, `x = k` compared
  with the rounded integer), where every other engine widens it (RR 10.2.3.5; the review of X228, O2, and what stood
  beside it). `tests/fp/compl_long_ints.a68` (expected values in exact arithmetic) on the compiled engines and the
  stage-1 interpreter.
- **X230a**: natively two complex numbers with a NaN part are unequal, at every size (`z = z` is FALSE and `z /= z`
  TRUE for `z = nan I 1`; RR 10.2.3.7.f, g): the native emitter read the comparison of a part by its zero flag alone,
  which an unordered comparison sets too, and asks the parity flag now as the real comparison does; the reference
  interpreters and the C path were right (the review of X228, O1). `tests/run/compl_nan_equal.a68`: every size, a NaN
  in either part, values, variables, row elements, a choice and the mixed forms, on every engine.
- **X229**: a thread's cache of the collector goes back where the thread ends (`rt/sys/src/gc.rs`): the destructor of a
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

- **X220f** `78a8733`: a label definition or a completer directly in a module's prelude or postlude is refused with `E-SYN-54`
  (Foundation §4.10, Amendment 4; Lindsey and Boom 4.9.1.e, f; decisions D123, D124), X220a's postlude labels and
  completers included, told at the label or the `EXIT` with nothing else of them (no `E-SYN-35`, no `W-before`); units
  separated by commas in a prelude are `E-MOD-6`, as in a postlude. A clause or a routine
  text inside a prelude or a postlude keeps its labels and completers (`BEGIN ... l: ... END`), and so do the inputs
  of a session. What X202 built for jumps of a prelude over its declarations goes with it (a declaration handed on with
  the mark of its elaboration by a module on the stack; `E-MOD-21` for a packet compiled for itself whose prelude jumps
  over what an accessor applies), each piece first shown to be reached by no program of the checks. The tests of X138
  and X202 with such labels became one refusal test, two were rewritten with the tail of the prelude in a clause, and
  the amendment's legal module is a test of its own; the module generators make the refused text.
- **X225c** `0de5735`: `FLEX` in a formal declarer is `E-MODE-137`, for `PROC` and `PURE PROC` alike (RR 4.6.1.b, g: `FLEX` is
  virtual or actual only; D124): a parameter, a yield, an identity, a cast, a specification, an operator's plan, a
  union's constituent, and a field of a structure in any of them; it was taken. `REF FLEX [] INT` stays (virtual), and
  so do `STRING` and a declared flexible mode there, which name the deflexed mode. GNU's `FLEX []INT list = 10` is
  refused with it (its two execute tests are in the allow-lists).
- **X225b** `1c03335`: the declarer after `FUT` is formal wherever `FUT` stands (Foundation 1.3.1 Amendment 4, §2.13.1; D124):
  bounds or `FLEX` there, directly, in a field or in a row's element, are `E-SYN-55` in an identity, a parameter, a
  cast, behind `REF`, a generator, a variable declaration and a mode declaration; a `REF`, `PROC`, `PURE PROC` or
  `UNION` inside keeps its own rule (`E-MODE-137`). The check of declarers had no arm for `FUT`: `FUT [1 : 3] INT`
  and `FUT FLEX [] INT` were taken everywhere, and the declarers behind them went unchecked.
- **X225a** `da70d74`: a formal declarer specifies a deflexed mode (RR 4.6.1.b; Foundation 1.3.1 Amendment 4, §2.13.1; D124)
  in the mode table itself: the parameters and the yield of a routine mode, `PURE` or not, the mode after `FUT`, the
  constituents of a union, and a formal declarer by itself. `PROC (STRING) STRING` is `PROC ([] CHAR) [] CHAR` (a
  routine of the one was no value of the other, `E-MODE-110`), `FUT STRING` is `FUT [] CHAR`, `UNION ([] STRING,
  INT)` is `UNION ([] [] CHAR, INT)`, `STRING s = ...` declares `s` of the mode `[] CHAR`. `FUT V` elaborates no
  bound of `V`. What a program that names both spellings means changes with it (GNU Algol 68 and Algol 68 Genie keep
  them apart): a conformity clause whose specifiers name both takes the first that fits, and an operator of an inner
  range on one spelling hides one outside on the other, also a module's; refused now are a union of the two
  spellings (`E-MODE-103`), a union of one and a name of the other (`E-MODE-138`), two operators of one range on
  operands the two spellings relate (`E-ID-7`), two modules of one revelation that publicize such operators
  (`E-MOD-3`). The interface format is 2: an object of an earlier build is `E-MOD-20` (the order of union tags).
- **X224b** `fd587ca`: `spec/foundation_specification.md` is Foundation 1.3.1 with its Amendments 1 to 4 (annex A-46 to
  A-53): failures of several constituents, events not mended, durable and foreign callbacks, labels and
  completers in a module (§4.10, `E-SYN-54`), the declarers after `FUT` and of `PURE PROC` formal (§2.13.1,
  `E-SYN-55`); both codes are in the catalogue, never issued until X220f and X225 (D124).
- **X224a** `7dbe132`: our `E-SYN-54` (a size beyond those PA/68 provides, D103) is `E-SYN-61` and our `E-SYN-55` (the in
  part of a case clause, D110) is `E-SYN-62` (D124): Foundation 1.3.1 Amendment 4 gives `E-SYN-54` and `E-SYN-55`
  meanings of its own, and the owner kept the specification's numbers.
- **X221c** `4345e00`: complex results and the real check, by manifest 7's rule (the coordinator's decision of 2026-12-14).
  Without the check a complex division by zero yields what the formula gives (`(1 I 0) / (0 I 0)` is two NaNs); it
  failed on every engine under every check set. Under the check a complex result of `+ - * / **`, the assigning forms
  and the monadic `-`, `+`, `CONJ` with a part that is not finite fails as a real result does, the real part first,
  and the name of an assigning form keeps its value; a divisor's or a negative power's zero norm is a division by zero;
  the formula's steps are not checked. No engine checked those parts, and the native engine let `RE` and `IM` of a NaN
  part through where the others failed. Through C a complex operation takes C's operators under the check, as a real
  one does, and a complex `/:=` through a NIL name fails at the name there too (it said division by zero). Tests:
  `compl_ieee`, `compl_check_steps`, sixteen `fail_compl_*`, `compl_nan_ieee` (X212's
  `compl_check_nan` fails now), `tests/repl/compl_check.in`, `compl_check_long.in`, `tests/fp/compl_long_ieee.a68`
  and six `tests/fp/fail_compl_long_*`; `tests/tools/nanrule-check.py` holds the C path's choice of operators.
- **X221b** `a4f24aa`: a real to a negative power whose power is zero (`0.0 ** -1`, also a product of factors that underflows) is
  `F-division-by-zero` under the real check at every size, as D95 has it for every division by zero: the Report divides
  1 by the power (RR 10.2.3.5.g). Every engine said "real overflow"; without the check the value is the formula's
  infinity, as before. The roadmap's `SHORT REAL` `0.0 ** -1` through C (an infinity under the check) had been repaired by
  X212; it has its test now (`tests/run/fail_pow_zero_short.a68` beside the other sizes, `pow_zero_ieee.a68`,
  `tests/fp/pow_zero_long.a68`). Zero to a negative real power (`0.0 ** -1.0`, the prelude's `REAL ** REAL` at every
  size) is the same division by zero under the check (IEEE 754's pow signals one there); it was "real overflow"
  (`tests/run/fail_powr_zero*.a68`, `powr_zero_ieee.a68`).
- **X221a** `4253455`: a `LONG REAL` or `LONG LONG REAL` denotation is the correctly rounded value of the x87 format on the
  native engine and the JIT too. The native text had the denotation's digits (`.tfloat`), which the assembler takes at
  a tie to the neighbour towards zero (`LONG 18446744073709551615.5` was 2^64 - 1, through C and on the stage-1
  interpreter 2^64) and refuses where they are some thousand; now the emitter writes the bit pattern, which `NUMTEXT`
  works out in integers from the places of the denotation reader (`real_pattern_of_text`): the first stage's host has
  no x87 `LONG REAL`. `tests/fp/long_denotations.a68` reads 70 denotations bit for bit, expected from exact rational
  arithmetic. `E-MODE-139` decides by the same rounding (`real_text_beyond`): a real denotation whose correctly rounded
  value is no finite value of its size is refused at every size, where the first 40 digits had decided and a text at or
  above the tie compiled (an infinity, through C a failure at run time); FP8's `464` is taken (it rounds to 448).
- **X219**: the front end's refusals for Beta 1. A `PAR` whose parentheses hold one unit or a series (`PAR (a)`,
  `PAR BEGIN a END`, `PAR (a; b)`) is `E-SYN-57`, as a `DPAR` is: a parallel clause is two units or more separated by
  commas (RR 3.3.1.c); it was a clause of one constituent or of the units of the series.
  A generator before an identity definition (`LOC INT x = 3`, `HEAP PROC f = INT: 1`, also `VEC`) is
  `E-SYN-60`: an identity declaration has a formal declarer and no generator (RR 4.4.1.a, c); the word went nowhere and
  the declaration was an identity's.
  Two operators of one symbol in one range on unions related by a constituent (`UNION (INT, BOOL)` and `UNION
  (INT, CHAR)`: `INT` unites to both; RR 7.1.1.k, l) are `E-ID-7`, and an operator of an outer range is hidden where a
  range between declares such a one (RR 7.2.1.a; a formula that meant it is `E-MODE-127`): the identification and the
  coercer asked only whether one operand mode as a whole was firmly coerced to the other. GNU Algol 68's compile test
  `balancing-1.a68` (two operators on unions that share `VOID`, to which `VOID` unites) is refused by that rule.
  In a session an operator of a later input hides a related one of an earlier input (`doc/repl.md`).
  `E-EFF-2` at its edges (Foundation 5.3.4): an identifier in a deterministic body or a pure routine text is
  judged by its a priori mode too, so a voided `stand out` (`stand in`, a channel, a `FILE` parameter of a pure text) is
  refused; a union, structure or row that holds a routine on a `FILE` holds no `FILE` value, so an `INT` united into
  one and a parameter of such a mode are taken (they were refused). `newline` in the list of a `print` inside a body
  is now told as the transput routine applied as a value.
  A row without bounds in an actual position of a mode declaration (`MODE Bag = STRUCT ([] INT items, INT n)`) is
  `E-MODE-136` (RR 4.2.1.b; decision D121), its message naming `FLEX [1 : 0]` for a row of any length and `REF []` for
  a row another owns: the declaration was taken, and every variable of the mode held an empty row in that field that
  took no other. Behind `REF` and in a union or a routine mode such a row stays legal (`MODE Writer = PROC (INT, REF []
  CHAR, INT) INT`).
  A malformed UTF-8 sequence is `E-LEX-100` wherever it stands, in a comment, a pragmat, a string, a format text
  and the prose of a Markdown source too (`spec/manifest.md` 3.3); a U+FFFD written in a source, which cannot be told
  from one read for such a sequence, is refused as well and written `'(uFFFD)` in a string (D122). The bootstrap
  stage's reader decodes every text by the Unicode Standard's maximal subparts as the runtime does (GNU Algol 68's
  library made nothing of a sequence cut short at the end of a text, so the program ran, and took a quote, a comment's
  end or a newline into a sequence), a session's lines and the first-stage reference interpreter's reads included; a
  session input that holds only a comment shows the lexer's diagnostics; the lexer keeps at most 200 of them.

- **X220e** `2b5d747`: a pragmat between the symbols of a module construct or a priority declaration changes nothing (RR 9.1.1.f,
  9.2). The link's and the skeleton's scans of the tokens took a pragmat for the end of what they read: a pragmat
  before the enclosed clause of an access clause, behind `ACCESS`, a comma or `PAR`, between two revelations, in a
  head, between `=` and `DEF` or behind `MODULE` gave the operators and priorities of the module to the wrong range (16
  for 36 on every engine) or no module at all (a given one was taken for a program, one looked for by its name not
  found: `E-MOD-2`), and `PRIO UPON = PR ... PR 9` was `E-SYN-30`. Every such scan steps from symbol to symbol through
  one routine that passes over pragmats (review of X220, old).

- **X220d** `0b9a455`: what the enquiry of an `ELIF`, `OUSE` or `|:` part declares is seen by the parser in the parts behind it
  (RR 3.4.1.b, c, l: such a part is a choice clause of its own, whose enquiry holds its parts). The skeleton made their
  ranges siblings, so a priority, an operator, a mode or a module declared there was not seen in the `THEN`, `ELSE`,
  `IN` or `OUT` part behind: plain Report programs printed wrong values (`ELIF PRIO UPON = 9; ...; TRUE THEN 1 UPON 2 *
  3` gave 16 for 36) or were refused (`E-ID-1` for a mode), on every engine, and an access clause there took a module of
  the range around. The program generator writes the shape in every `ELIF` and `OUSE` part (review of X220, old).

- **X220c** `89a7f09`: which module a call names, by the tokens as by the nodes (the parser reads the operators, priorities and
  modes a revelation brings before the identification). A revelation whose clause begins with `PAR` or `DPAR`
  revealed into the range around the access clause, where that range's own priority of an operator came first:
  `ACCESS Shape PAR (... 1 UPON 2 * 3 ...)` with Shape's `UPON` at priority 9 beside the range's at 1 printed 16 where
  36 is right, on every engine, and Shape's operators leaked behind the clause for the parser. A call that a bold word
  of another kind hides (`E-MOD-19`) is refused by the identification alone now: for the parser it names the module it
  would name if nothing hid it, so the text reads as written and `E-MOD-19` comes first (the parser told syntax errors
  before it). And a mode, an operator or a priority that a revelation reveals hides a module of that word around its
  clause, as one declared there does (Companion M 4.2): `ACCESS X (ACCESS M (...))` where X publicizes `MODE M` is
  `E-MOD-19`; it named the module M around.

- **X220b** `bcc8bbd`: D80 at an access clause in Lindsey and Boom's order (3.6.2.a, b): a call of a module of a range that is not
  made yet fails where the search for the first uninvoked module takes its indication, behind the invocations that
  search made before it and before those of its own module's head. So `ACCESS A, B` with B declared behind the clause
  runs the prelude of A first and then fails at B, and a jump out of A's prelude leaves B untested (the program goes
  on). Until now every call of a clause, and of the heads it invokes through, was tested before anything was invoked.
  The lowering tests each call in the routine that invokes the first module of its block (on every engine); the
  models of both generators of module programs test there too, and choose a failing program as before, so a seed
  keeps its programs; and mod-gen's model no longer takes a recursion beyond its interpreter for a missing declaration
  of a module (it ended the tool on seeds 3130 and 3264 of the ranges kind).

- **X220a** `03db997`: a declaration, a label or a completer directly in a module's postlude is refused (`E-MOD-6`: a postlude
  is a series of units, Lindsey and Boom 4.9.1.f), units separated by commas there too, and so is a particular program
  given with `--prelude` beside the program (`E-MOD-11`; it was linked and never elaborated). All were taken without a
  word. A particular program given with `--standard` is told by `E-MOD-17` alone, and one given beside a packet
  compiled for linking no longer draws an `E-MOD-9` that names an empty module. What a postlude declares goes into a
  clause of its own; a transcript's module, a packet of the separate compilation tests and `fail_pub_outside`'s golden
  moved so, and two compile tests of GNU Algol 68 that declare in a postlude stand in the corpus allow-lists; both
  generators of module programs write such a postlude among the texts that must be refused. A label or a completer in
  a prelude, which LB 4.9.1.e refuses too, is still taken (the roadmap).

- **X222c** `dee4929`: the checks of a module compiled for itself are its compilation's wherever its code runs: they held only
  in its own object's inline code; natively the runtime's helpers it calls (a `LONG INT` `+`) asked the program's, with
  `--opt` the routine the optimiser put in place took the program's on both compiled paths, and the reference
  interpreter and the sessions ran its source under the program's (and applied its `PR check` pragmats to the whole
  program). The interface says them (`checks N`, in the digest); every engine takes them for the unit, the native and
  the C emitter decide an operation's checks by its node's unit, and the runtime's helpers ask by node where some code
  has other checks than the program's (a module registers its checks by its key, an object holding another unit's code
  the ranges of its nodes). The native emitter hands the runtime every node of an object compiled for linking with its
  key (eighteen places wrote it bare: a failure there in a module's object was positioned by another node), the
  vector kernels' helpers among them (natively they took the program's checks: a library module compiled for itself
  summed under them, also where a device was offered the sum). A helper asks the checks only where the value would
  fail, and the ranges are found by halving: a program's own operations pay nothing for a module apart.
  `tests/sep/checks_apart`, `tests/sep/kernels_apart`; a generator of 120 cases (ten operations, six ways of applying,
  both directions) on ten engines in the change's notes.

- **X222b** `9a77ac5`: the modules found for an input of a session follow one rule. A module whose elaboration completed stays
  as the session's whatever becomes of the input, also where the input is thrown away (its own module never began):
  the next inputs see it, it is not found or elaborated again, and the end revokes it. The module whose elaboration was
  cut stays where it stood as a dropped unit of its own (a jump back into its prelude is `F-scope`, its postlude is not
  elaborated), and the next access finds and elaborates it again. Before, such modules went with the input: a routine
  one of them stored into a variable of an earlier unit ran another routine in the interpreting session, and in the
  compiled one its failures were positioned and its checks asked at the next input's nodes. A module the session keeps
  is now the text it elaborated, also where its file changed later (the interpreting session died in the tool, the
  compiled one could not load the next input), and a last input refused at compile time no longer keeps the session's
  end from revoking its modules. `tests/repl/thrown_store.in`, `thrown_group.in`, `thrown_jump.in`, `thrown_twice.in`,
  `thrown_library.in`, `kept_text.in`, `end_refused.in` on both session engines.

- **X222a** `793592b`: `posix_exit (n)` in a session ends the session with status n on both session engines, as it ends a
  program (`spec/observability.md` O-3.4: the status it chooses is the process's); the interpreting session took it
  for the end of the input, kept the input as dropped, said nothing and went on. Nothing is revoked behind it, as
  behind a program's; so where a given prelude, a module found for an input or a postlude at the end calls it. The
  reference interpreter ends the process where `posix_exit` is called, as the compiled engines do: inside a routine a C
  function calls back the function no longer runs on (on `pa68run` and `pa68i FILE` too), and the status is n modulo
  256 on every engine (the stage-0 interpreter gave 255 for 4294967298). `tests/repl/posix_exit*.in`,
  `tests/ffi/sessions/callbacks_posix_exit.in` on both engines, with the status a transcript's session must end with
  (`FILE.status`, which `repl-check.py` now reads), `tests/ffi/callbacks_posix_exit.a68` and
  `tests/run/posix_exit_wide.a68` on every engine.

- **X223** `b46384e`: the nightly's `diff-check.py` (`check-diff-engines`, `check-opt-corpus`) takes `--no-gnu` out of a test's
  flags as `run-check.py` does: X215's two run tests in PA/68's own dialect (`fail_callback_durable`,
  `fail_callback_operator`) were handed the pseudo-flag, every engine refused it alike, and the nightly of 2026-12-14/15
  failed those two steps.

## 2026-12-14

- **X218** `2cd6b2c`: the generated programs of mod-gen's second kind (`tests/tools/modpub.py`) no longer expect `E-MOD-3` of a
  text that is legal. Seed 3071, program 30 (the repository's validation of d67c2612) added `PUB MODULE Zqh` to a
  module Kappa that one revelation reveals with Delta, which publicizes a module Zqh; but where Kappa's publications
  are revealed further out the new module takes the call of Zqh between, the revelation's call of Kappa then names the
  Kappa that Kappa publicizes, and no two modules Zqh are revealed: every engine ran the text, rightly (a module call
  is identified in the nest outside its revelation, and a revelation is a range of that nest: Lindsey and Boom
  3.6.1.a, d and 4.9.1.c). The generator keeps the calls of every revelation, of every head and those that made each
  range of a revelation, and adds a module only where no call on which what the revelation names depends would see it;
  a refused candidate is drawn as before and replaced with a stream of its own, so a seed's programs and its other
  texts stay (59 clash texts of 72 060 programs change, nothing else: seed 1 and the seeds 3000 to 3599).
  `tests/mod/pub_module_retaken.a68` pins the legal shape (an identifier, a mode and an operator with its priority, in
  five positions), `pub_module_retaken_clash.a68` the clash beside it, `pub_module_retaken_heads.a68` three shapes in
  which the call sees the new module through a head with `PUB`.

- **X215**: routines given to C functions (spec/foreign_interface.md 4.4 as revised by D120). A routine argument of a
  C call is a trampoline for the call on every engine: a stub of pages the runtime makes (written while not
  executable, then executable and never written again) that leads to an adapter the compiler writes for the
  signature, natively and through C, or in the reference engine to one generic entry that comes into the
  interpreter through the entry it hands with every call. A jump, a failure or a stop that would leave a callback
  through the C frames waits for the call to return; meanwhile every callback of the call yields its pending value,
  which the new pending part of a hole gives (`NEST C "f" PENDING SHORTEN 1`; zeros by default). A C function that
  calls a trampoline after its call ends the process with status 70. New codes `E-FFI-14` (a pure hole takes pure
  routines), `E-FFI-16` (a pending part that does not fit). Durable trampolines (X215c): a program declares the
  intrinsics `callback` and `release callback` for each signature (`PROC durable = (Handler h) FOREIGN: NEST PA68
  "callback"`, the only intrinsics a program may name; `E-FFI-15` for another shape); C may keep the `FOREIGN` handle
  and call it during any later call; a call after the routine's environ has ended is `F-scope` (D74's rule), one of an
  impure routine inside a task and a release of what is no durable trampoline that lives are `F-implementation`.
  Callbacks from other threads (X215d, D120): a thread the runtime does not know asks the program's main thread, which
  runs the callback as a logical task of its own at a poll or where it waits (a failure there is the program's, a jump
  out is `F-scope`); a call marked `BLOCKING` goes to a thread of its own while trampolines live, so that the main thread
  serves meanwhile; a callback on the thread of such a call runs in the task that made it; while a durable trampoline
  lives a program whose tasks are halted waits for a callback; a constituent that a sibling's jump ends inside a callback
  ends behind its C functions' returns.  Two reviews' repairs: the adapters keep r15; a routine is called by its call's
  own task alone (status 70 else); tasks made in a callback are not cancelled from outside it; truth values in
  structures C passes are 0 or 1; a jump to fin waits for the C call's return; a name C gives has the callback's scope on
  every engine; a request of another thread holds its trampoline; a released durable stub names no later trampoline; a
  served callback runs again at the next poll; a session answers what a failed input served and completes the C
  functions it is inside; a request that waits costs the polls nothing.

- **X212** `d67c261`: four old disagreements of the engines that V7c's review met, and their siblings. `SIGN` of a `SHORT REAL`
  natively (every value but +0 gave 1) and of a NaN on the first stage's reference interpreter (-1; 0 by RR
  10.2.3.4.q); one message, "dimension D of a row of N", for `LWB`, `UPB` and `ELEMS` beyond a row's dimensions;
  and the NaN of every real operation (spec/manifest.md 9, the owner's decision): of binary64 and binary32 the left
  NaN operand quieted, the default NaN of an invalid operation with the sign set, the x87 rule for `LONG REAL`, the
  sign alone for `-`, `ABS` and `+`, the payload's leading bits through `LENG` and `SHORTEN`, a function of a NaN
  that NaN, one NaN of each sign in FP8 and FP4. The C path asks helpers that undo what the C compiler commutes and
  folds, the reference interpreter decides the NaN itself. `COMPL` `*` and `/` by one formula on every engine: the C
  path computed `SHORT COMPL` in binary32 a step at a time and narrowed `LONG COMPL`'s operands and temporaries to
  binary64, the second stage's reference interpreter computed `LONG COMPL` in binary64 and kept `SHORT COMPL` parts
  unrounded. Under the real check a `SHORT REAL` result that is no number fails through C too, and the native `+`
  (in packed loops too) and `LENG` to `LONG LONG REAL` test their operand. The C path's binary64 operations where a
  NaN can be seen are the SSE2 instruction in an `asm` statement, at the price of C's operators; a power with an
  integral exponent takes C's operators under the real check.

- **X214b** `1a4036b`: a named book keeps the bounds `establish` gave it when it is opened again in the same run (D111 with D119,
  the review's r02): the prelude keeps them by the book's identification and gives them again where `open` links a file
  with the book. A book established in another run is opened without them (the host file keeps the text only), a
  documented difference. `newline` on associated rows spaces nothing, as the Report has it (their logical end stands
  behind the last page); a test pins it (the review's z01).
- **X214** `6d5a532`: the transput's differences from the Report's routines are repaired (decision D119). A picture a flush takes
  ahead is staticized when the next value takes it, not at the end of the call that took it; the own insertion of a
  choice picture is staticized behind the chosen literal, that of a format pattern's picture with the picture that
  ends the pattern's format, with the second insertions of the collections such a picture ends. A file has the moods
  the Report's `open`, `establish`, `associate` and `reset` give, and a layout routine on a file in neither mood is
  undefined (`F-transput`; it was taken as written); `set` goes to the logical end before it calls its routine.
  `newline` and `newpage` in read mood in the line or the page of the logical end call the routine for the logical
  end at once (a stream's one page is read to its end), and a line of a book in memory written beyond its room is
  read as far as its room. `set` inside the logical file beyond its line and `set char number` beyond the line being
  read are undefined, as on a stream; a string read stops at the terminator the file has at each character.
- **X213** `1ec54c7`: an event routine of a file that yields TRUE and changes nothing of the file is the failure
  `F-event-not-mended` on every engine (decision D118): the condition is asked again at the same position, and where it
  still holds and the state of the file is as before (its view by what it holds, position, logical end, what was read
  or written by any way, moods, format), compared where the Report asks again, it would hold for ever. A routine that
  changed something is asked again or goes on as the Report says; the end of a stream that is read is asked of its
  descriptor again first, so a routine that waits for more input goes on. No count of calls or restarts stands
  anywhere: a format end met again with nothing changed since the last one fails too. `set char number` beyond its line
  and a number wider than its line are the Report's undefined, as is a suggestion for a character error that is not
  expected. `tests/tools/mended-check.py` is the peer of a pipe and a terminal.
- **R3** `817e9c6`: the roadmap's rewrite towards Beta 1: its "Next" has the Beta 1 gate, each condition of the stage table with
  what it still needs; every open item begins with the release it belongs to; cost notes and measurements went to
  `doc/` (17 texts), stale lines went (every item was read against the code on main). Two rows of
  `spec/conformance.md` (`VEC`'s devices, imported interfaces) and a paragraph of `spec/foreign_interface.md` section
  12 (reads of a pipe) said what was no longer so.
- **X217** `73a43b2`: the number of the work behind 0.5.0 is `0.6.0-dev` (`pa68_version`), by the roadmap's rule on version
  numbers: the releases since 0.3.0 had left the released number standing, so a build of main said `0.5.0`.
- **X211** `8923d0c`: a declaration without a declarer declares a routine (RR 4.4.1.b, d, f; 4.5.1.c). `PROC n = 3` declared an
  `INT`, `PROC n := 3` (also with `HEAP`, `LOC`) was taken and ended in an IR fault on every engine, `OP X = 3` declared an
  operator no formula found: a source of no routine mode is `E-MODE-147`, in both dialects (Algol 68 Genie and GNU Algol
  68 refuse every such form; no program of the corpora, the MC Test Set or the generators has one), and so is a
  procedure variable or an operation without a plan whose source is a routine but no routine text. A second name of a
  routine (`PROC h = fs[1]`) stays PA/68's extension of the identity declaration (`spec/manifest.md` section 12): one that
  a module on the stack hands on no longer faults in the lowering, and a packet compiled apart writes it into its
  interface with its mode, a procedure variable `PROC v := (INT x) INT: ...` with its routine text's declarer (both were
  holes without a mode, and every accessor failed). `PURE` qualifies a source that is itself a routine text, and nothing
  else: it went to the next routine text the coercion pass analysed, the first one inside the source or the text of a
  declaration further down that the source applies (a routine with an effect ran in parallel bodies, and the verdict
  depended on the order of the declarations); `PURE PROC m = q` of an unqualified `q` is `E-MODE-3`. `PURE PROC f := ...`
  and `LOC PURE PROC f ...` are `E-SYN-59`, and `LOC PROC f := (INT x) INT: ...` declares a variable of the unqualified
  mode (`LOC` was read as `PURE`). The generator `a68gen.py` writes a procedure variable with a routine text.
- **X216** `791bea0`: `check-septime` through C counts the program's entry `pa_program` (X210: the runtime's `main` calls it) among
  the program's own functions: with `--opt` the C compiler puts the whole program in place there, and the separately
  compiled form of three workloads had no function the placement grid could be seen to move (the nightly of 2026-12-13).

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
