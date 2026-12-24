# Conformance Statement — Parallel ALGOL-68 (“PA/68”)

## Companion document C, Draft 1 (2026-11-27)

**Status:** Draft, true of the implementation it is released with; it becomes final, and the
diagnostic codes frozen, at Beta 1 (`ROADMAP.md`, the table of releases). It says, construct by construct, what of the
Foundation Specification (Release 1.3.1 with its Amendments 1 to 7), of the Revised Report it builds on, of Companion M (`spec/modules.md`) and
of Companion F (`spec/foreign_interface.md`) the implementation does: implemented, or excluded by name with the reason
and the place where a program meets the exclusion. It restates nothing: the specification says what a construct means,
`spec/manifest.md` what PA/68 chooses where the Report leaves the choice, `doc/diagnostics.md` what each code means.
Every sentence here that says something works or fails was tried on the four engines (`pa68run`, `pa68nrun`,
`pa68crun`, `pa68jrun`) when this draft was written; where a test of the repository holds the claim, the row names it,
and the whole check (`make check`) runs it on every change.

### Reading conventions

* “Foundation §n” is the Foundation Specification, “RR” the Revised Report in the edition of Foundation §0.2, “M §n”
  Companion M, “F §n” Companion F, “manifest n” a section of `spec/manifest.md`, “Dn” a decision of the owner.
* The column “Status” has four words. **yes**: implemented as specified. **chosen**: implemented; the Report or the
  specification leaves the choice, and the manifest states PA/68's. **otherwise**: implemented, and not as the
  specification says; the row says how, and why. **excluded**: not provided, by a
  decision of the owner or of the specification itself (an optional facility); the row says what a program meets
  instead. Where it says “not in 1.0”, a later release may provide the construct, which refuses no program accepted now
  (D131); `doc/differences.md` says what to write meanwhile.
* "Every engine" means the reference interpreter, the compiled engines (natively and through C) and the interactive
  engine. The reference interpreter of the first stage, built by GNU Algol 68, has limits of its host that the
  others do not have; section 11 lists them.

---

## 1. Representation (RR 9, manifest 3, 4; Foundation §1.1)

| Construct | Status | Where a program meets it |
|---|---|---|
| UPPER stropping, bold words of letters and digits folded to capitals (D24) | yes | every program |
| POINT stropping | yes | every tool reads the program in it with `--point` (manifest 4.2, D97; `tests/run/point.a68`, X163); without the switch `.BEGIN` is refused (`E-LEX-100`) |
| RES stropping | excluded | not in 1.0 (manifest 4.2, D131): reserved words in small letters are read as tags, and the program is refused (`E-SYN-20`, `E-ID-2`) |
| SUPPER stropping (GNU Algol 68's) | chosen | with `--supper`, a compatibility regime for texts written for GNU Algol 68, in no profile of PA/68 |
| comments `# #`, `¢ ¢`, `CO CO`, `COMMENT COMMENT`, `{ }` (nesting), `NOTE ETON` with `--gnu` | yes | `tests/lex/conventions.a68` |
| pragmats `PR PR`, `PRAGMAT PRAGMAT` | yes | six are read (`check`, `link`, `real exceptions`, `stop: revoke`, `main stack`, `task stack`; `doc/options.md`), any other is passed over and told by `W-pragmat` (manifest 4.4, D96; `tests/run/pragmat_unknown.a68`, X162) |
| tags with blanks and underscores in them (`rec db query` is `recdbquery`) | yes | manifest 4.3 |
| worthy characters, the cent sign and `⏨` | yes | an unworthy one is `E-LEX-100` |
| UTF-8 sources; a malformed sequence refused (manifest 3.3) | yes | `E-LEX-100` wherever it stands, in a comment, a string, a format text and the prose of a Markdown source too, at both stages (the tools of both read it as U+FFFD by maximal subparts); the replacement character U+FFFD written in a source is refused too, a string writes it `'(uFFFD)` (D122; `tests/run/fail_malformed_utf8.a68`, `fail_malformed_end_*`) |
| string breaks `''`, `'n`, `'t`, `'r`, `'f`, `'(u0041)` | chosen | manifest 3.4; a wrong one is `E-LEX-105` |
| Markdown units (`.a68.md`, D25) | chosen | the fenced blocks are the program (manifest 4.8; `tests/run/*.a68.md`) |

## 2. Modes (RR 2.1.3, 4.6, 4.7, 7; Foundation §2.1 to §2.3; manifest 2)

| Construct | Status | Where a program meets it |
|---|---|---|
| `INT`, `REAL`, `BOOL`, `CHAR`, `BITS`, `BYTES`, `STRING`, `COMPL`, `SEMA`, `FILE`, `CHANNEL`, `FORMAT` | yes | |
| the sizes: integers and bits of 8, 16, 32, 64, 128 bits, `LONG LONG` as `LONG`; reals FP4, FP8, binary32, binary64, FP80; `BYTES` of 8 to 128 characters (D29) | chosen | manifest 2; the enquiries of manifest 2.4 have those values. The first-stage reference interpreter computes `LONG REAL` in binary64 (section 11) |
| a size beyond those (RR 2.1.3.1.d, D103) | chosen | `E-SYN-61`; with `--fold-sizes` every tool reads it as the longest or the shortest (manifest 2.6; `tests/run/sizes_folded.a68`, `fail_sizes_folded.a68`) |
| `REF`, `PROC`, `STRUCT`, `UNION`, rows of one or more dimensions, `FLEX` | yes | the number of dimensions has no limit of its own |
| recursive modes, well formed by RR 7.4 and not by "a cycle through `REF` or `PROC`" (Foundation §2.3) | yes | `MODE A = REF A` and `MODE P = PROC P` are `E-MODE-2`; `MODE Q = PROC (REF Q) REF Q` is taken |
| equivalence of modes (RR 7.3) | yes | |
| deflexing of values, all the way down (RR 4.7.1) | yes | since X128; `tests/run/deflex_unions.a68` |
| deflexing of a formal declarer (RR 4.6.1.b): in a routine mode, `PURE` or not, after `FUT`, in a union, and by itself (Foundation §2.13.1, Amendment 4) | yes | since X225a: `PROC (STRING) INT` is `PROC ([] CHAR) INT`, `FUT STRING` is `FUT [] CHAR`, `UNION ([] STRING, INT)` is `UNION ([] [] CHAR, INT)`, and `STRING s = ...` declares `s` of the mode `[] CHAR` (`tests/run/formal_deflex.a68`, `tests/modes/formal_deflex_modes.a68`). Where a program names both spellings, what it means changed with it: a conformity clause whose specifiers name both takes the first that fits, an operator of an inner range on one hides one outside on the other, a module's too (`tests/run/formal_spellings.a68`), and a union of both spellings, a union of one and a name of the other, two operators of one range on operands they relate and two modules of one revelation that publicize such operators are refused (`E-MODE-103`, `E-MODE-138`, `E-ID-7`, `E-MOD-3`; `tests/run/fail_formal_spellings.a68`, `fail_formal_reveal.a68`). GNU Algol 68 and Algol 68 Genie keep the spellings as written (a routine of the one is no value of the other there) |
| a mode declaration with an actual declarer (RR 4.2.1.b) | yes | a row without bounds there (`MODE Bag = STRUCT ([] INT items)`) is `E-MODE-136` (D121; `tests/run/fail_mode_bounds.a68`): `FLEX [1 : 0]` for a row of any length, `REF []` for a row another owns; behind `REF`, in a union and in a routine mode a row has no bounds (`tests/run/mode_flex_fields.a68`) |
| a union of one mode, an incestuous union (RR 4.6.1.s, 4.7.1.f) | yes | `E-MODE-103`, `E-MODE-138` |
| two operators of one range whose operands are unions that are firmly related (RR 7.1.1.k, l) | yes | `OP F = (UNION (INT, BOOL) a) INT` beside `OP F = (UNION (INT, CHAR) a) INT` is `E-ID-7` (`tests/run/fail_firm_unions.a68`; Algol 68 Genie takes them), and such an operator of an inner range hides the outer one (`fail_firm_unions_hidden.a68`) |
| transient names of the parts of a flexible row (RR 2.1.3.6.c; Foundation §2.2) | yes | kept, such a name is `E-MODE-145` |
| a flexible name takes rows of other bounds; a name that is not flexible does not | yes | `F-bounds` for the second |

## 3. Clauses, declarations and units (RR 3, 4, 5, 8; Foundation §2.4 to §2.12)

| Construct | Status | Where a program meets it |
|---|---|---|
| serial clauses with labels and completers (`EXIT`) | yes | a declaration behind a label of the same clause is `E-SYN-35` (RR 3.2.1.b) |
| a semicolon before the closing symbol of a clause (not produced by RR 3.2.1.b) | otherwise | taken as if it were not there and told (`W-separator`, D65); an empty clause and a comma, a label or `EXIT` with no unit behind are `E-SYN-41` |
| collateral clauses; parallel clauses (`PAR`) | yes | section 6 |
| conditional, case and conformity clauses, with `ELIF`, `OUSE`, `OUT` and their brief forms | yes | a conformity clause without `OUT` that names no alternative for a constituent is told (`W-conformity`) |
| loops with `FOR`, `FROM`, `BY`, `TO`, `WHILE`; the loop's environ elaborated once (RR 3.5.2) | yes | |
| mode, priority, identity, variable, operation and routine declarations | yes | `E-SYN-39`, `E-SYN-40`, `E-SYN-43` for the forms the Report does not produce |
| the bounds of a mode declaration elaborated where the mode is applied, in an environ around the declaration's (RR 4.6.2) | yes | `tests/run/mode_bounds.a68` |
| assignations, identity relations (`IS`, `ISNT`, `:=:`), generators (`LOC`, `HEAP`), selections, slices, trims, revised lower bounds (`@`), calls, formulas, routine texts, jumps, casts | yes | |
| hips: `SKIP`, `NIL`, jumps in strong positions only (Foundation §2.5) | yes | `SKIP` where no unit stands is `E-SYN-45`, a hip where no strong position gives a mode `E-MODE-111`, `NIL` where a value is wanted `E-MODE-134` |
| displays and vacuums in strong positions only, of two units at least (Foundation §2.8) | yes | `E-MODE-118`, `E-MODE-128`, `E-MODE-129` |
| denotations of every size | yes | one its mode cannot hold is `E-MODE-139` |
| the coercions: deproceduring, dereferencing, uniting, widening, rowing, voiding (RR 6); balancing | yes | `E-MODE-110`, `E-MODE-112`, `E-MODE-113` |
| identification (RR 7.2), an outer operator hidden by a firmly related one of an inner range (RR 7.2.1.a) | yes | `tests/run/fail_hidden_operator.a68` |
| the scope of a routine is its necessary environ (Foundation §2.10) | yes | a routine text that needs nothing of a block leaves it |
| scope conditions checked statically where they can be and at run time otherwise (Foundation §2.10, §2.11) | yes | `F-scope`; told before the run where the scope pass sees it (`W-scope`) |
| the scope of a heap name: older than the outermost range of the program (RR 5.2.3.2.a, D63) | chosen | a routine over the outermost range assigned to a heap name is `F-scope` (manifest 7) |
| the environ of the actual parameters of a call and the operands of a formula (RR 5.4.3.2.a, 5.4.2.2) | chosen | a name that a local generator makes there is local to it: `INT v = (LOC INT := 0) +:= 1` is `F-scope` (manifest 7) |

## 4. The standard environment (RR 10; Foundation §3.8, §9)

| Construct | Status | Where a program meets it |
|---|---|---|
| the environment enquiries, the standard characters (`flip`, `flop`, `errorchar`, `null character`, `blank`) | chosen | manifest 2.4, 3.2 |
| the operators of every size: arithmetic, `BITS`, `BYTES` (`bytes pack`, `ELEM`), `COMPL`, strings, `LWB`, `UPB`, `ELEMS` | yes | `ABS` of a word with its first bit set is the negative integer of that pattern (D27), `ROUND` of a half goes away from zero (D26) |
| the operators that widen an integral operand (Foundation §9.1, Amendment 5) | yes | at `SHORT SHORT` and `SHORT SHORT SHORT` the integer at its exact value, at the other sizes widened first, as the Report writes it (`tests/run/mixed_forms.a68`, `tests/fp/mixed_forms_long.a68`) |
| integral arithmetic beyond its size | chosen | wraps (D27); `--check=overflow` makes it `F-integral-overflow`, which the reference interpreter and the interactive engine check by default and the compiled engines do not (`doc/options.md`) |
| the mathematical functions of every format, `pi` | chosen | one implementation per format, the same bits on every engine (manifest 9, `doc/floating.md`) |
| `L next random`, `L last random`, `L random` of every size (RR 10.2.3.12.k, 10.5.1) | yes | a state and a sequence of its own for each size; the sequences belong to the language (`doc/libraries/random.md`, `tests/tools/random-check.py`) |
| `L last random` begins at `ROUND (L max int / L 2)` (RR 10.5.1.a) | chosen | worked out in integers: at the two smallest sizes `L max int` is no value of `L REAL` |
| `SEMA`, `LEVEL`, `UP`, `DOWN` (RR 10.2.4) | yes | a semaphore nobody gave a level is `F-nil-dereference` |
| `whole`, `fixed`, `float`, `char in string`; conversions correctly rounded (manifest 9) | yes | `fixed` and `float` are held to the Report's text in rational arithmetic, the reading of reals to a correctly rounded conversion (`make check-lib`: `tests/tools/realwrite-check.py`, `realread-check.py`) |
| formatless, formatted and binary transput; `print`, `read`, `put`, `get`, `printf`, `readf`, `putf`, `getf`, `putbin`, `getbin` | yes | `tests/transput`; the syntax of a format text is checked (`E-SYN-46` to `E-SYN-50`) |
| files and channels: `open`, `establish`, `create`, `associate`, `close`, `lock`, `scratch`, the standard channels and files, `make term`, `standconv`, `make conv` | yes | files on the stand back channel lie in the file their identification names (`tests/transput/books.a68`) |
| `associate` with the Report's rows of characters and with the name of a string (D64) | chosen | `tests/transput/associate.a68`; the string receives the text at every new line and at `close` |
| conversion keys (RR 10.3.1.2.d, 10.3.1.3.dd) | chosen | one key, which every channel has: a character is its own external character, the external text is UTF-8. A key that `standconv` has not yielded is undefined (`F-transput`) |
| the pages, lines and characters that `establish` is given (D111) | yes | they bound a stream on the stand out channel and a named book on the stand back channel: writing behind the last page calls `on physical file end`, `F-transput` without a routine; a size not above 0 is no bound, an extension (manifest 12, `tests/transput/establish_pages.a68`) |
| `backspace`, `set char number` on an output stream | chosen | the position steps back in the line being written, not behind what has been written out, and nothing is put in the place of that (`F-transput` there; manifest 12, `doc/transput.md`) |
| the length of a line of an output stream | chosen | no end: a line of an output stream goes on (`doc/transput.md`); three programs of the MC Test Set that write until the line ends are not run (section 12) |
| an event routine that yields `TRUE` and has changed nothing, and a format that begins again and ends again for the same value with nothing changed (Foundation §3.8, Amendments 2, 6 and 7) | yes | `F-event-not-mended`; what counts as a change is the Foundation's, what the message names is in manifest 12 (`doc/testlists.md`, “Transput events reported as mended” and “A format that begins again”) |
| events: `on logical file end`, `on physical file end`, `on page end`, `on line end`, `on format end`, `on value error`, `on char error` | yes | |
| an event routine whose environ has ended, called by the file (D74) | chosen | `F-scope` where the file calls it, whatever the environ is: a range, a clause of labels, a loop's control, the specification of a conformity clause; a routine of a format likewise |
| a `FILE` value and its event routines (D75) | yes | a copy of a `FILE` has event routines of its own and shares the position with the original |
| a routine of a format whose environ has ended, called by the file (D76) | chosen | `F-scope` where the file calls it; a routine whose own environ lives is called (`tests/run/fail_format_scope_block.a68`, `format_scope_own.a68`) |
| a write the system refuses (D73) | chosen | `F-transput` with the system's text, status 1 |
| `flush` (D77) | yes | an extension of the prelude: what a file holds goes where its text goes, and the file stays open |
| a file read while the program writes it or makes it anew through another descriptor; a pipe or a named pipe read by its name | chosen | a read takes what the file holds at the program's place when it is made, a line of a pipe when its newline has come, on every engine; the descriptors of one file are one file whatever its names (`tests/run/files_anew.a68`, `files_devices.a68`, `tests/tools/pipes-check.py`; `doc/transput/streams.md`, "When a file is read"); the GNU compatibility layer's `fopen` takes its flags with GNU Algol 68's values and meaning (`tests/run/files_flags.a68`) |
| bytes that are no UTF-8 in what a program reads | chosen | the Unicode Standard's substitution of maximal subparts: one U+FFFD for each ill-formed sequence, the well-formed bytes behind it kept, by every way of reading (`tests/tools/pipes-check.py`, `tests/native/reader_test.c`; `doc/transput/streams.md`, "When a file is read") |
| program structure: the particular prelude and postlude, the label `stop`, one user task, an empty system task list (RR 10.1, 10.4, 10.5; Foundation §4.9) | chosen | |
| the library prelude for extension libraries (Foundation §9.4) | otherwise | the libraries are modules found by name (`rt/lib`, `doc/libraries.md`): `ROWS`, `PARALLEL`, `RANDOM`, `TEXTS`, `CHARS`, `ENCODINGS`, `CTEXTS` |
| the purity classification of the standard environment (Foundation §9.3) | yes | `doc/purity.md`; `random` inside a deterministic body is `E-EFF-4` |

## 5. Choices and undefined situations (Foundation §0.4, §0.7; manifest 6, 7, 10)

| Construct | Status | Where a program meets it |
|---|---|---|
| S1, S2, S3, S5 to S9: the selected orders of manifest 6 (collateral units, displays, operands, destination before source, `FROM` `BY` `TO` once, bounds, identity relations, declarations) | chosen | as the manifest says |
| S4: the order of the primary and the actual parameters of a call | chosen | every engine, with and without the optimiser, elaborates the primary first and then the actual parameters in source order (decision D94, X161; `tests/run/call_order.a68`: a routine variable a parameter assigns, a call, a closed clause, a choice, a deprocedured identifier, a slice; an identifier applied before its declaration fails before the parameters, `fail_call_order.a68`). Until X161 the parameters came first |
| a subscript or a trim outside its row; a row of other bounds assigned to a name that is not flexible | chosen | `F-bounds` (the `bounds` check; `--check=no-bounds` drops it in compiled code, D28) |
| integral division by zero | chosen | `F-division-by-zero` |
| real division by zero, real overflow, an invalid real operation | chosen | under the `real` check (the default, D37): a real or complex division by zero is `F-division-by-zero` (manifest 7, decision D95), also a real or complex number to a negative power whose power is zero and zero to a negative real power (X221), an overflow or an invalid operation `F-real-exception`, also in a part of a complex result (X221). `PR real exceptions ieee PR` or `--check=no-real`: the IEEE 754 values propagate |
| dereferencing `NIL` | chosen | `F-nil-dereference` |
| an undefined value where it is detected: `REPR` of what is no character, a call of an undefined routine, an application before its declaration is elaborated (D80) | chosen | `F-undefined-value`; for the last the message names the identifier, the operator, the module declared in a range or the mode whose bound is a routine of its own (D80 as the owner extended it, X153), on every engine, and the compiler also tells it before the run where it sees it (`W-before`); a mode applied through the declarer of another mode declaration too (`tests/run/fail_before_bound_deep.a68`) |
| every task halted at `DOWN` (Foundation §4.3) | chosen | `F-deadlock`, status 72 |
| a zero step of a `DPAR FOR` | chosen | `F-loop-step` |
| the stack or the memory exhausted, a row beyond the address space | chosen | `F-resource-exhaustion`, status 71, on every engine; the reference interpreter by the depth of its calls (manifest 10, `PA68_CALL_DEPTH`), and section 11 has its memory and the interactive engine's; a task's stack is the task's failure where the runtime can unwind it (D115, manifest 10) |
| the size of the stacks (Foundation §8.7, D117) | chosen | `PR main stack SIZE PR`, `PR task stack SIZE PR` in the program, or `PA68_MAIN_STACK`, `PA68_TASK_STACK` (manifest 10); a size that is none is `E-SYN-58` (`tests/run/stack_pragmat_forms.a68`) |
| a dimension with more than `max int` elements, a trim whose upper bound is no integer | chosen | `F-implementation`, status 70 (manifest 10); a row without elements has any bounds (`[max int : - max int]`) |
| `assert` of a false condition | chosen | `F-assertion`, always checked |
| storage that a program reads before it writes it | chosen | the zero pattern of its mode on every engine (D16: a character is a blank, a row has no elements) |
| a nesting of brackets deeper than 1024 levels | chosen | `E-SYN-1` (manifest 10; `tests/run/fail_nesting.a68`) |

## 6. Report concurrency (Foundation §4)

| Construct | Status | Where a program meets it |
|---|---|---|
| parallel clauses with concurrent progress (Foundation §4.2) | chosen | the constituents are fibers of one thread that change only at `DOWN`, at a parallel clause of their own and at their end (`doc/cabi.md`); litmus L2 prints 42 |
| a jump out of a parallel clause ends its other constituents (Foundation §4.3) | yes | |
| a failure in a constituent is a program failure | yes | |
| several constituents fail; a failure while the others are halted (Foundation §4.3, Amendment 1) | yes | one failure is the program's and the others are dropped, and it is never `F-deadlock` (`tests/run/fail_par_two_fail.a68`, `fail_par_fail_halted.a68`) |
| every task halted while a durable callback lives (Foundation §4.3, Amendment 3) | yes | the program waits for the call; released, it is `F-deadlock` (`doc/testlists.md`, “`deadlock` with durable callbacks”) |
| the memory model SC-IA with the inseparable actions I1 to I6 (Foundation §4.4.2, §4.4.3) | yes | the constituents are fibers of one thread (the row above), so every execution is an interleaving of whole actions |
| the relaxed memory model (Foundation §4.4.5) | excluded | optional; not provided: `--memory-model=relaxed` is an unknown switch (status 2), `PR memory model relaxed PR` is passed over and told (`W-pragmat`) |
| a call of a C function marked `BLOCKING` in a constituent (F §5.3) | yes | the other constituents go on while it waits (F §12) |

## 7. The deterministic extensions (Foundation §1.6, §1.7, §2.13, §5, §6, §8)

| Construct | Status | Where a program meets it |
|---|---|---|
| the Report profile and the extended profile, a unit's profile recorded and its pragmat (Foundation §0.3, §1.7; manifest 5) | yes | the command line chooses (D88): with `--report` every tool reads the program with neither the extensions' words nor the module facility's reserved, and the compiler records the profile at the head of its text (`tests/run/report_profile.a68`, X155); without it a Report program that declares such a word is refused (a syntax error). Only the program has a profile, `PR profile ... PR` is passed over (`W-pragmat`), a session of `pa68i` refuses the switch. `E-MOD-5` is never issued: a program of the Report profile accesses no module |
| the vector generator `VEC` (`spec/vec.md` §2 to §4, §9; decisions D87 to D90) | yes | with no library of devices attached `VEC` is `HEAP` on every engine, a VEC name has the heap's scope (`tests/run/vec.a68`, `fail_vec_scope.a68`), `W-vec` where no part of the value could lie with a device; its declaration as a mode indication is `E-SYN-53`. With OpenCL's or CUDA's devices attached its storage lies where a scheduler of shared memory places it, and the library's whole-row operations and the bodies of pure `DPAR FOR` loops run there (0.5.0 and behind it, `doc/vec.md`, `doc/vec/bodies.md`); several devices and the precision of every mode on devices are not built (`ROADMAP.md`) |
| `PURE PROC` and `FUT` in the mode system: equivalence, well-formedness, placement (Foundation §2.13.1 to §2.13.3) | yes | `MODE F = FUT F` is `E-MODE-2`, `FUT REF INT` `E-MODE-1`, `FUT VOID` `E-EFF-8`, both told at the declarer (`tests/run/fail_fut_codes.a68`; until X157 at the first line of the standard prelude); the mode after `FUT` and the parameters and the yield of a `PURE PROC` are deflexed in the mode table, as those of a `PROC` (`FUT STRING` is `FUT [] CHAR`; X225a) |
| the declarer after `FUT` and the declarers of `PURE PROC` formal in every context (Foundation §2.13.1, Amendment 4) | yes | bounds or `FLEX` after `FUT` are `E-SYN-55` in every position, a variable declaration and a generator included (`tests/run/fail_fut_declarers.a68`, `fut_declarers.a68`); `FUT STRING` is `FUT [] CHAR`; `FLEX` in a formal declarer of a `PROC` or a `PURE PROC`, and anywhere else, is `E-MODE-137` (RR 4.6.1.b, g; `tests/run/fail_formal_flex.a68`) |
| relaxing in strong positions only, no coercion into `PURE PROC`, none out of `FUT` (Foundation §2.13.4) | yes | `E-MODE-3`; `f + 1.0` of a future is `E-MODE-127` |
| the preference of a derivation without relaxing (Foundation §2.13.4.1) | yes | a pure routine unites into the `PURE PROC` constituent; `E-MODE-5` is never issued |
| operator identification with qualified modes: no relaxing at a firm operand, relaxing in a strong alternative of a balanced operand (Foundation §2.13.5) | yes | the three applications of `APPLY` there come out as the section says |
| the reference-distinguished operator families (Foundation §2.13.5.1) | otherwise | no check of its own (D66): the Report's independence (`E-ID-7`) and hiding leave it nothing to find; `E-PURE-4` is retired (manifest 12) |
| `SKIP` in a `FUT` position, the initial content of a `FUT` variable: a completed future (Foundation §2.13.6) | yes | it may be held, assigned, handed on and captured; `AWAIT` of it fails at once, without a task and without a wait, with `F-undefined-value` ("awaiting an undefined future"): the value it is completed with is undefined, and PA/68 detects it (manifest 7), on every engine (`tests/run/fail_await_*.a68`, `tests/run/future_skip.a68`; X227: from X154 it yielded the zero pattern of the mode, until X154 it was a segmentation fault) |
| transput of a value with `FUT` or `PURE PROC` in its mode (Foundation §2.13.7) | yes | `E-MODE-4` |
| the scope of a future: the newest scope among what it captures; its result checked when it is published (Foundation §2.13.8) | yes | `F-scope`; a routine made inside the body over a value the body holds is `F-scope` as the result (D69) |
| `DPAR` (Foundation §5.5): a row or a structure by the mode required, children by index | yes | in a void position `E-EFF-7` |
| `DPAR FOR` (Foundation §5.6): a row `[1 : n]` | yes | without `TO` `E-SYN-36`, with `WHILE` `E-SYN-37`, a zero step `F-loop-step` |
| `ASYNC`, `FUT`, `AWAIT` (Foundation §5.8, §5.9) | yes | captures at initiation; `AWAIT` twice yields one value |
| `SNAPSHOT`, the capture rules C1 to C6 and the explicit capture list (Foundation §5.3) | yes | `E-CAP-1` to `E-CAP-5`, `E-EFF-1` |
| the static prohibition list (Foundation §5.3.4) | yes | `E-CAP-1` to `E-CAP-5`, `E-EFF-1` to `E-EFF-8` (`tests/effects/rejected.a68`) |
| the least failing index decides, later children may be cancelled (Foundation §5.11.2) | yes | the failure names its task path (`main/DPAR@...[1]`) |
| propagation through `AWAIT` (Foundation §5.11.3) | yes | a note `propagated through AWAIT` behind the failure |
| the deterministic primitive set (Foundation §5.12.1) | yes | a routine outside it in a body is `E-EFF-4`, an operator `E-CAP-4` |
| a mode declared outside an `ASYNC` clause or a pure routine text whose bound is elaborated as a routine (it declares, loops, generates locally, holds a routine text or applies its own mode again), applied inside it | excluded | not in 1.0 (D131): `E-EFF-100` (`tests/run/fail_bound_body.a68`); in a unit of a `DPAR` and the body of a `DPAR FOR` such a bound runs, over the frame of the creator, which waits (`tests/run/bound_in_bodies.a68`) |
| the floating-point policy (Foundation §5.12.3; manifest 9) | yes | no contraction, no reassociation; the same bits on every engine (`make check-fp`) |
| the pure routine text: permitted dependencies, closure creation, recursive groups (Foundation §6.2) | yes | `E-PURE-1` to `E-PURE-3`; a pure routine holds the values it was made with; a group is one defining list |
| `PURE OP` | yes | |
| optional dynamic isolation (Foundation §5.14) | excluded | optional; not provided: `F-isolation` is never issued |
| the cancellation of a future that nothing can reach (Foundation §8.6 b) | chosen | the Foundation permits it, and PA/68 does not use the permission: such a future runs until it ends or the program does; a program can tell only by the time it takes |
| shutdown: running and pending futures cancelled, their failures dropped (Foundation §8.9) | yes | a failure of a future nobody awaited is dropped without a word, also with several workers |
| the abandoned failures listed under `PA68_DIAGNOSTICS=verbose` (Foundation §8.9: an implementation may; O-3.5) | excluded | not in 1.0 (D131): the variable is not read, `W-abandoned-failure` is never issued |
| logical task paths and failure reports (Foundation §8.8; O-3) | yes | `FILE:LINE:COLUMN: error F-...: ... in task main/DPAR FOR@...[2]` |
| imported interfaces: qualified modes, pure operations, readiness, frozen closures, the profile, trust (Foundation §6.3) | yes | a module compiled apart is read through its interface: `PURE` and `FUT` stand in its declarers, the profile in its head, readiness and frozen closures are rules of the facility, and whether a purity was checked or is the programmer's word (`NEST PURE C`) stands beside the name (X248) |

## 8. Modules (Companion M; Foundation §4.10)

| Construct | Status | Where a program meets it |
|---|---|---|
| module declarations in packets and in any range, joined definitions, preludes and postludes (M §3.1 to §3.3) | yes | |
| invocation by access clauses and revocation behind them, also in routines and loops, with storage of its own every time (M §3.4) | yes | an access clause in a routine invokes at every call |
| `fin`, and `PR stop: revoke PR` in the particular program (M §3.4 (8), D70) | chosen | a jump to `stop` elaborates no postlude, one to `fin` does, and so does `stop` where the program has the pragmat |
| `PUB`, revelations, `PUB MODULE`, `ACCESS PUB` (M §3.2, §3.5, §4.1, §4.2) | yes | `PUB` where nothing can be publicized is `E-MOD-7`; two revealed declarations that are not independent `E-MOD-3` |
| modules found by their names (M §6; spec/modules.md 10) | chosen | `name.a68` beside the program, in a directory of `-I`, in the installation's library, and in the other directories `doc/options.md` names; none found is `E-MOD-2` |
| the requirement of M §3.4 (5) for a module elaborated at every invocation | yes | `F-scope` |
| the requirement of M §3.4 (5) for a module whose storage is laid out for the run | yes | `F-scope`, and `W-scope` where the compiler sees it: `REF INT r = ACCESS Purse (coins)` (`tests/mod/fail_static_yield.a68`); the storage itself lives for the run |
| the scope of a routine text over what the modules of its access clause declare (M §3.4 (5); LB 3.6.2.a) | otherwise | where the text is a value, the newest invocation among the modules whose declarations it applies, so a module may keep it for its postlude (`tests/mod/text_scope.a68`); in the text of another module that is elaborated at every invocation, over what that module takes from the module it accesses, the invocation of the module whose text it is: `F-scope` where it is kept longer (spec/modules.md 10); a format text over what the modules declare has the scope of the place it stands in, so kept by a module elaborated at every invocation it is `F-scope`, where the static form runs it (spec/modules.md 10, ROADMAP) |
| the invocations of one access clause, those its heads make included, have one scope (LB 3.6.2.c, p. 34) | otherwise | laid out for the run, as LB says: a routine of one module kept by another (`tests/mod/static_one_scope.a68`); elaborated at every invocation, each is newer than those before it, and that is `F-scope` (`tests/mod/fail_stack_one_scope.a68`): each invocation lives in the frames of the one before, and memory safety needs the order (spec/modules.md 11). The form is decided by the whole program: one access clause elsewhere that invokes a module in a routine puts it and the modules invoked with it on the stack |
| an access clause that invokes in a constituent of a parallel clause, or directly in a format text or in a bound | excluded | not in 1.0 (D131): `E-MOD-14` (an access clause around, or a routine that holds the clause, is the way out; in a format text or a bound a routine text, a loop or a label between is enough: `tests/mod/invoke_behind.a68`) |
| a mode of a module elaborated at every invocation whose bound is elaborated as a routine (it declares, loops, generates locally, holds a routine text or applies its own mode again), applied in the text of another such module | excluded | not in 1.0 (D131): `E-MOD-14`; applied in the module's own text or in a clause that accesses the module it runs (`tests/mod/stack_bound_handed.a68`) |
| a module declared in a range of an input of a session, or of a module compiled for itself | excluded | not in 1.0 (D131): `E-MOD-15`; a module in a file is found from both |
| a declaration in a module's postlude, or units separated by commas in its prelude or its postlude (`E-MOD-6`, LB 4.9.1.e, f) | yes | `E-MOD-6` (`tests/mod/fail_postlude_series.a68`) |
| a label or a completer directly in a module's prelude or postlude (`E-SYN-54`, Foundation §4.10, Amendment 4; LB 4.9.1.e, f) | yes | `E-SYN-54` (`tests/mod/fail_module_labels.a68`); a clause or a routine text in either keeps the Report's (`tests/mod/module_clause_labels.a68`) |
| a program with more than one particular program (`E-MOD-11`) | yes | a particular program given with `--prelude` beside the program is `E-MOD-11`; a compilation whose last unit is a module has none, and is a module compiled for itself (spec/modules.md 10) |
| selective import (M §4.3) | excluded | not in 1.0 (D131, D134): `ACCESS M [x]` is a syntax error (`E-SYN-23`); `E-MOD-4` is never issued |
| profiles across modules (M §4.5; Foundation §1.7, Amendment 6) | yes | the profile is the program's alone, and a module is extended-profile text in every program; a program of the Report profile accesses no module, so `E-MOD-5` is never issued |
| an option that refuses trusted contracts, imposed interfaces, the module map (M §5.3, §5.4, §6.2) | excluded | not in 1.0 (D131): `E-MOD-10` is never issued, `--modules-map` is an unknown switch (status 2); interfaces, their digests and the mark of trust are there (section 7, and separate compilation in section 10) |
| the words of the facility reserved only where the facility is enabled (M §1.3) | yes | with `--report` they are the program's own; without it `MODE DEF = INT` is `E-MOD-1` |
| holes for ALGOL 68 text, stuffing packets, definition module packets, `EGG` (M §6.4, D71) | excluded | `EGG` is an ordinary bold word |
| an access clause naming the standard environment | otherwise | `ACCESS STANDARD` is `E-MOD-18`: its declarations are seen everywhere |
| a module hidden by a mode, an operator or a priority of a range around the access clause | yes | `E-MOD-19` |

## 9. The foreign interface (Companion F)

| Construct | Status | Where a program meets it |
|---|---|---|
| C functions as routines (`NEST C "name"`), scalars, structures, names and rows of one dimension as parameters, on every engine (F §2, §3) | yes | `tests/run/foreign.a68`; a mode with no C type is `E-FFI-2` |
| C objects (`NEST C "optind"`, `NEST C "&optind"`) and `FOREIGN` (F §2.1, §4.3) | yes | `tests/ffi/objects.a68` |
| the marks `PURE` and `BLOCKING` (F §5.2, §5.3) | yes | `E-FFI-4` to `E-FFI-6`, `E-FFI-11`, `E-FFI-12`; a function marked `PURE` is called in deterministic bodies on the programmer's word |
| link pragmats (F §7) | yes | `PR link "m" PR`; a malformed one is `E-FFI-10` |
| the padding a C function sees is zero (D72); what it writes into a value it was given is lost (D83) | chosen | `tests/ffi/padding.a68`, `tests/ffi/written.a68` |
| intrinsics (`NEST PA68`) outside the units of the standard environment | yes | `E-FFI-8`, but for `callback` and `release callback`, which a program declares for itself (F §4.4, D120) |
| an unknown intrinsic name inside those units (`E-FFI-7` by F §10) | otherwise | a failure where it is reached, not a refusal (F §12) |
| routines as parameters of a C function (callbacks, F §4.4): for the length of the call, durable until they are released, called on the calling thread and on others | yes | `tests/ffi/callbacks.a68`, `callbacks_durable.a68`, `callbacks_threads.a68`; a jump, a failure or a stop leaves once C has returned |
| variadic C functions | excluded | F has no mapping for them (D131): a hole's mode fixes the parameters. A hole of a fixed mode onto such a function is outside F's contract: a real argument may arrive wrong |
| a fault inside a C function (F §5.5: reported where the system lets it) | otherwise | the program ends by the system's signal, without a line of PA/68's |
| a structure with a flexible array member (C99 6.7.2.1) | excluded | a structure's row field has no C type (`E-FFI-2`), and a row without bounds is no field of a mode declaration (D121): a C function sees a row as a parameter (its elements, number and stride) or behind `REF` |

## 10. The tools and the observability companion (spec/observability.md)

| Construct | Status | Where a program meets it |
|---|---|---|
| diagnostics as `FILE:LINE:COLUMN: error CODE: MESSAGE`, codes per family (O-2.1, O-2.4) | yes | `doc/diagnostics.md`, held to the sources by `make check-codes`; from Beta 1 on every code keeps its meaning, its class and its number (`tests/codes.frozen`, D131) |
| the tests that Foundation §10.3 lists for Amendments 2 to 7, Amendment 1's rule of §4.3 and §10.4's category 4 (Foundation §10.2: requirements linked to their tests) | yes | `doc/testlists.md`, a row an item, held to the tests and to the targets that run them by `make check-testlists`; the items no test can hold in PA/68, and where a test pins what differs from the Foundation's words, stand there as findings for the owner |
| the statuses 0 to 3 and 70 to 72 (O-3.4) | yes | `doc/options.md`; the tools that dump a pass end with 3 where a text is refused, and a fault of the compiler's verifier is 70 |
| the check set: `bounds`, `overflow`, `real` (O-4.1) | otherwise | those three names (`--check`, `PR check LIST PR`); the scope, nil, undefined-value and assertion checks of O-4.1 are always on and have no names (D78: `--check=nil` is refused); there is no isolation check (section 7) |
| the standard environment given with an option of its own (D79) | chosen | `--standard`; a unit of the standard environment given with `--prelude` is `E-MOD-16` |
| diagnostics as JSON (`--diagnostics=json`), `-Werror`, `PA68_DIAGNOSTICS`, recording and replay (`--pa68-record`, `PA68_REPLAY`; O-2.5, O-6) | excluded | not in 1.0 (D131): the switches are unknown (status 2), the variables are not read (a failure is a line of text under `PA68_DIAGNOSTICS=json`); `E-RT-1` is never issued |
| the scheduler's seed and forced suspension, exploration, the debugger's package, explained parallelization, traces (O-6 to O-8) | excluded | not in 1.0 (D131): no construct of the language; the positions and names a debugger reads are there (`doc/native.md`) |
| the interactive engine (Foundation §7.4) | yes | `pa68i`, interpreting or compiled (`--native`): an input is one declaration or one unit, the value of a unit is shown (`doc/repl.md`) |
| separate compilation, interface files (Foundation §4.10, §6.3; M §5) | yes | a prelude packet of one module is compiled for linking with its interface and digest (`pa68c --module`, `pa68nc -c`, `pa68cc -c`; `E-MOD-9`), since 0.3.0 (`spec/modules.md`, "Separate compilation, the first cut"). Two limits of it, not lifted in 1.0: such a module cannot be accessed where every call of a routine would invoke it (`E-MOD-14`), and cannot publicize a module (`E-MOD-21`) |

## 11. Limits of single engines

| Limit | Engine | Where a program meets it |
|---|---|---|
| `LONG REAL` and `LONG COMPL` in binary64, and the long double of a C function rounded to it | the reference interpreter of the first stage | manifest 12; from the second stage on the format is FP80, as in the compiled engines |
| bounds, subscripts and numbers of elements in 32 bits | the reference interpreter of the first stage | `F-implementation` beyond them (manifest 10); a row `[max int : - max int]` among them |
| the memory exhausted ends the interpreter with its host's abort ("Virtual memory exhausted"), not with `F-resource-exhaustion` (the depth of its calls does) | the reference interpreter of the first stage | manifest 10 |
| a recursion without an end takes the system's memory before it ends | the interactive engine | the MC Test Set's `oper05` |
| what a program takes from the heap is kept until it ends: no collector (Foundation §8.3, §8.4) | programs compiled through C (`pa68cc`, `pa68crun`) | a limit of that engine, by decision (D131; `doc/differences.md`); the native engine, the interactive engine and the interpreter from the second stage on collect |
| the arguments of a C function: six integral and eight real ones in registers and thirty-two words beyond them | the reference interpreter | `F-implementation`, status 70 (F §12); the compiled engines take any number |
| what a run allocates is kept until it ends | the reference interpreter of the first stage | a long program runs out of memory there first: the MC Test Set's `simp06` and `smio10` are not run there (`tests/mcts/expect.txt`) |

## 12. The MC ALGOL 68 Test Set

Grune's Revised MC ALGOL 68 Test Set (version 3.1, 190 programs; through https://www.algol68.org) is run by `make check-mcts`
on three engines against `tests/mcts/expect.txt`, where the workspace has the file: 118 programs run with an output
judged right, 43 are refused, 25 fail at run time and 4 are not run. Every outcome there has its reason in the table:
the failures are the Report's undefined situations with PA/68's classes (section 5), among them two programs that
assign a routine over the outermost range to a heap name (D63) and two that keep a name generated in an operand or a
bound (manifest 7); the programs not run are one that runs until the machine gives up and three that write until the
line of the standard output ends (section 4). Four marks name an engine that does something else today, each a limit
of section 11 (`oper05`, `simp06`, `smio10`, `stow08`).
