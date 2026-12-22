# The Foundation's test lists against the tests

Foundation 1.3.1 (`spec/foundation_specification.md`) says in its section 10.3 which tests the rules of its Amendments 2
to 6 shall have: transput events reported as mended (Amendment 2, §3.8, with Amendment 6's state of the file), the
reserved words of the extensions (Amendment 6, §1.7), `deadlock` with durable callbacks (Amendment 3,
§4.3), labels and completers in a module (Amendment 4, §4.10), the declarers of the qualified modes (Amendment 4,
§2.13.1) and the operators that widen an integral operand (Amendment 5, §9.1; with §10.9's inputs). Amendment 1 (§4.3:
one failure of several constituents, a failure before `deadlock`) has no list there, and §10.4 adds three entries to its
category 4. This document holds each item of those lists against the tests of the repository, one row an item: the
list's own words (a quotation), the tests that hold the item, the targets of the whole check that run them, and the
configurations of Foundation §10.7 in which they run (`ref` the reference interpreter, `aot` the compiled engines
through C and natively, `jit` the interactive engine, `opt` with the optimiser, `workers` at more workers than one; a
dash claims none).

`make check-testlists` (`tests/tools/testlists-check.py`, in the first half of the whole check) holds the tables to the
tree: every row quotes words that the Foundation has, names at least one test, every test is a file of the tree and is
run by a target the row names (read from the Makefile's recipes as make expands them), every target the row names is a
target of `CHECKS_ONE` or `CHECKS_TWO` that runs one of the row's tests, and every configuration the row claims is that
of a command line that runs one of its tests. A target runs a test where a recipe line of it names an engine that runs
programs (`pa68run`, `pa68i`, `pa68crun`, `pa68nrun`, `pa68jrun`) and the test, itself or by a glob or a directory, or
where the line runs the test itself (a check tool that is its programs' peer, as `mended-check.py`): a line that hands a
test to the compiler or to a dump only (the IR listing, the levels and homes of the native text, the devices' texts, the
golden dumps of a pass) does not run it, and the tests that the separate compilation's tool runs (`sep-check.py`, given
the build and not an engine) are named in the rows' prose, not counted. Every part of the six lists (cut at their
semicolons, colons, commas and full stops) is quoted by some row of either table, so a row dropped whose words were the
only quotation of a part is told, and so is an item the owner adds.

What the check does not hold, and the record does by its reading: how many rows an item needs where a list ranges over
events or sizes ("for each event", "at every size": E1 to E10 and W1 to W4 repeat one quotation an event or a group of
sizes, and one of them dropped is not told), and whether a test does what its row says (a test of another event in a
row's place is not told). A reviewer reads those. The same target runs, behind the check, what the lists ask for and no
other target runs: the transput events, the widening operators and the parallel clauses at four workers with and without
the optimiser (the parallel clauses at 128 too), the deadlock tests with durable callbacks on every engine and at one,
four and 128 workers, and the forms at `LONG` and `LONG LONG` on the interactive engine, with the optimiser and on the
interpreter that PA/68 built. A test that the record names is a test of the item for as long as its quotation stands in
the Foundation: when the owner revises a list, the check names the rows whose words are gone.

Where an item cannot be held by a test in PA/68, it stands in a table of its own with the reason; those, and the places
where a test holds an item but what the test pins differs from what the Foundation's text says, are the findings at the
end, for the owner (the record changes no rule and no golden: a finding is answered by the owner, then by a slice).

The tests themselves say what each shows (their `COMMENT`s); the expected outputs of those written for this record
(X238) were worked out before the first run: by hand from the Report's routines and the runtime's documented order of
the constituents (`doc/cabi.md`), and for §9.1 by the exact model of X232 (rational arithmetic, one rounding routine for
every format, X212's complex formula step by step; `plan/scratch/x238/gen_x238.py` writes the tests and their outputs).

## Transput events reported as mended (Amendment 2, §3.8)

The events the rule applies to: the logical file end, the physical file end, the page end and the line end (the Report
asks them again: RR 10.3.1.6.e to g, 10.3.3.1.a, 10.3.3.2.c), and the format end (the Report calls `undefined` after a
`TRUE` without a new format, RR 10.3.5.b, and §3.8 makes that call the same failure). The character that cannot be
converted on output (RR 10.3.3.1.b) does not arise in PA/68 (below, U1).

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| E1 | "a routine that mends the condition and returns `TRUE`, after which transput continues": the logical end, of a book and of a stream that grows | `tests/transput/event_mended.a68`, `tests/transput/event_turns.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E2 | "a routine that mends the condition and returns `TRUE`, after which transput continues": the physical end | `tests/transput/establish_pages.a68`, `tests/transput/event_turns.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E3 | "a routine that mends the condition and returns `TRUE`, after which transput continues": the page end | `tests/transput/event_mended.a68`, `tests/transput/event_turns.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E4 | "a routine that mends the condition and returns `TRUE`, after which transput continues": the line end, in formatless output and input, in `check pos` and for a number that does not fit its line | `tests/transput/event_mended.a68`, `tests/transput/event_turns.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E5 | "a routine that mends the condition and returns `TRUE`, after which transput continues": the format end, the routine giving another format | `tests/transput/event_mended.a68`, `tests/transput/format_restarts.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E6 | "a routine that returns `TRUE` having changed nothing, which yields a failure of class `event not mended` at the first test after its return, without a second call": the logical end, of a book and of a stream (the routine counts its calls) | `tests/transput/fail_not_mended_lfe.a68`, `tests/transput/fail_not_mended_stream.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E7 | "a routine that returns `TRUE` having changed nothing, which yields a failure of class `event not mended` at the first test after its return, without a second call": the physical end, of a stream and of a named book under a format | `tests/transput/fail_pages_true.a68`, `tests/transput/fail_pages_true_formatted.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E8 | "a routine that returns `TRUE` having changed nothing, which yields a failure of class `event not mended` at the first test after its return, without a second call": the page end | `tests/transput/fail_not_mended_page.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E9 | "a routine that returns `TRUE` having changed nothing, which yields a failure of class `event not mended` at the first test after its return, without a second call": the line end in formatless output, in `check pos`, for a number; a terminator made again, the routine given again and a mood turned are no change | `tests/transput/fail_not_mended_line.a68`, `tests/transput/fail_not_mended_check_pos.a68`, `tests/transput/fail_not_mended_item.a68`, `tests/transput/fail_not_mended_term.a68`, `tests/transput/fail_not_mended_itself.a68`, `tests/transput/fail_not_mended_mood.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E10 | "a routine that returns `TRUE` having changed nothing, which yields a failure of class `event not mended` at the first test after its return, without a second call": the format end (the routine counting its calls on another file), and a format restarted by `FALSE` that takes no value and changes nothing | `tests/transput/fail_not_mended_format.a68`, `tests/transput/fail_not_mended_format_once.a68`, `tests/transput/fail_format_restart.a68`, `tests/transput/fail_format_no_picture.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E11 | "with equivalent failure outcomes (§5.11.1) in every configuration of §10.7": the failure tests of E6 to E10, compared by class and task path (the goldens' `.diag`) on every engine, with and without the optimiser, at one worker and at four; the origin position is the program's call of the transput or layout routine, compared exactly (E18) | `tests/transput/fail_not_mended_lfe.a68`, `tests/transput/fail_not_mended_stream.a68`, `tests/transput/fail_pages_true.a68`, `tests/transput/fail_pages_true_formatted.a68`, `tests/transput/fail_not_mended_page.a68`, `tests/transput/fail_not_mended_line.a68`, `tests/transput/fail_not_mended_check_pos.a68`, `tests/transput/fail_not_mended_item.a68`, `tests/transput/fail_not_mended_format.a68`, `tests/transput/fail_not_mended_format_once.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E12 | "a routine that returns `TRUE` many times in succession, each time after a change that leaves the condition standing, which is called every time": the logical end, the physical end, the page end and the line end (formatless, in `check pos`, for a number), three changes of the position, the book or its logical end and then a mending call each | `tests/transput/event_turns.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E13 | "a book that another agent extends before the routine returns": a named pipe whose writer is the check, the routine waiting for its word, and a terminal on which a line is typed after the end of the input (the tool runs the four engines itself) | `tests/tools/mended-check.py` | `check-writes` | - |
| E14 | "`on format end` returning `TRUE` without a new format": having changed nothing, and having written a character (F3) | `tests/transput/fail_not_mended_format.a68`, `tests/transput/fail_not_mended_format_once.a68`, `tests/transput/fail_format_exhausted.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E15 | "each event that the Report does not test again": `on value error` (the name keeps its value, the routine is called once) | `tests/transput/event_mended.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E16 | "each event that the Report does not test again": a character error on input, mended, and with a suggestion that is not expected (F4) | `tests/transput/event_mended.a68`, `tests/transput/fail_not_mended_char.a68`, `tests/transput/fail_not_mended_char_formatted.a68`, `tests/transput/fail_char_suggestion.a68`, `tests/transput/fail_char_mood.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E17 | "each event that the Report does not test again": the logical end reached by `set`, a routine that yields `TRUE` having changed nothing, and the transput goes on | `tests/transput/pages.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E18 | "The origin position is that of the call of the transput or layout routine during which the event arose; the message names the event and the position in the file." (§3.8): the program's call of `print`, `write`, `printf`, `read` and `readf` (the routines of the prelude around `put` and `get`), a call through a routine variable, a call inside a routine of a format and the `putf` around it, an event routine left by a jump to the program and into an outer event routine, a constituent of a parallel clause halted at `DOWN` and one inside a call of a C function marked `BLOCKING`, a formula whose operator is a routine of the transput, a jump out of a mode's bound, a second name for a routine of the prelude, a routine of the program's; the failure tests of E6 to E10 compare their positions exactly | `tests/transput/fail_origin_print.a68`, `tests/transput/fail_origin_write.a68`, `tests/transput/fail_origin_printf.a68`, `tests/transput/fail_origin_read.a68`, `tests/transput/fail_origin_readf.a68`, `tests/transput/fail_origin_value.a68`, `tests/transput/fail_origin_format_unit.a68`, `tests/transput/fail_origin_format_outer.a68`, `tests/transput/fail_origin_jump_program.a68`, `tests/transput/fail_origin_jump_routine.a68`, `tests/transput/fail_origin_par.a68`, `tests/transput/fail_origin_blocking.a68`, `tests/transput/fail_origin_op_space.a68`, `tests/transput/fail_origin_op_page.a68`, `tests/transput/fail_origin_op_inner.a68`, `tests/transput/fail_origin_op_stale.a68`, `tests/transput/fail_origin_bound_plain.a68`, `tests/transput/fail_origin_bound_thunk.a68`, `tests/transput/fail_origin_second_name.a68`, `tests/transput/fail_origin_own_routine.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E19 | "For the state of the file (§3.8) they shall include, for each part of it, a routine that changes that part alone, leaves the condition standing and returns `TRUE`, which is called again": the position, the book and the logical end (`event_turns.a68`), what is written, by every way it reaches the file (`event_written.a68`), the format and the place reached in it (`event_mended.a68`, `event_places.a68`), the character and binary moods, the terminator (`event_mended.a68`), an event routine (`event_view.a68`; another text, or the text over another environ, `event_given_other.a68`); PA/68's files have no conversion key | `tests/transput/event_turns.a68`, `tests/transput/event_mended.a68`, `tests/transput/event_view.a68`, `tests/transput/event_written.a68`, `tests/transput/event_given_other.a68`, `tests/transput/event_places.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E20 | "and for each of the following a routine that does that alone and returns `TRUE`, which yields the failure at the first test: an event routine given to the file again, a terminator made again as it was, the reading or the writing mood turned where the Report sets it again": the routine given by itself, at another place of the text and by another routine | `tests/transput/fail_not_mended_itself.a68`, `tests/transput/fail_not_mended_given_elsewhere.a68`, `tests/transput/fail_not_mended_given_by_other.a68`, `tests/transput/fail_not_mended_term.a68`, `tests/transput/fail_not_mended_mood.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E21 | "a position moved and taken back, and characters read with the position taken back": a position moved by `space` and `backspace` and by `set`, a character read, a number and a string read, and beside the list a value that takes no room, a format brought to the same place again and a transput of no values under it (§3.8) | `tests/transput/fail_not_mended_moved.a68`, `tests/transput/fail_not_mended_read_char.a68`, `tests/transput/fail_not_mended_read_runs.a68`, `tests/transput/fail_not_mended_empty.a68`, `tests/transput/fail_not_mended_round.a68`, `tests/transput/fail_not_mended_flush.a68`, `tests/transput/fail_not_mended_flush_end.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |

| Id | Item | Why no test |
|---|---|---|
| U1 | "a character that cannot be converted on output (RR 10.3.3.1.b)" | PA/68's files have no conversion key (`doc/transput.md`, "Books, channels, files"): every character is written as it is, so the routine for character errors is never called on output and the event does not arise; the three routines of the list cannot be called for it (F1) |
| U2 | "a routine that returns `TRUE` many times in succession, each time after a change that leaves the condition standing, which is called every time": the format end | the Report does not ask the format end again behind a `TRUE`: it takes the new format, or calls `undefined` where there is none (RR 10.3.5.b), so a routine that changes something and gives no format is called once (E14, F3) |

## The reserved words of the extensions (Amendment 6, §1.7)

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| R1 | "The tests for the reserved words (§1.7) shall include: a program that declares them as mode indications, operators and priorities, accepted in the Report profile and rejected with `E-SYN-53` in the extended profile": each of the seven words in each of the three ways | `tests/run/report_words.a68`, `tests/run/report_profile.a68`, `tests/run/fail_reserved_words.a68`, `tests/run/fail_vec_reserved.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| R2 | "and a module that declares one of them and publishes it, rejected with `E-SYN-53` in its own text both where it is compiled for itself and where it is compiled with a program that accesses it, whether or not any text applies the word": found by a program that applies one of the words and by one that applies none; compiled for itself, and in the interface of a module compiled before a word was reserved (`tests/sep/reserved_words`: `sep-check.py` in `check-sep`) | `tests/mod/fail_reserved_applied.a68`, `tests/mod/fail_reserved_unapplied.a68` | `check-lib`, `check-opt` | ref aot jit opt |

## `deadlock` with durable callbacks (Amendment 3, §4.3)

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| H1 | "a program all of whose logical tasks are blocked while a durable callback exists, which waits and continues when foreign code calls it": the user task at a `DOWN`, then the two constituents of a parallel clause; a thread of the C library calls the callback, which raises the semaphores; in a session, a `DOWN` in a later input | `tests/ffi/deadlock_durable_waits.a68`, `tests/ffi/callbacks_ticker.a68`, `tests/ffi/sessions/callbacks_down_later.in` | `check-testlists`, `check-ffi` | ref aot jit opt workers |
| H2 | "the same program after the release of its last durable callback, which fails with `deadlock`": the tasks come to be halted after the release, and they are halted when the callback releases itself (defect D1, below, is repaired) | `tests/ffi/fail_deadlock_released.a68`, `tests/ffi/fail_deadlock_released_waiting.a68` | `check-testlists` | ref aot jit opt workers |
| H3 | "a program without durable callbacks, whose outcome is unchanged": the program of H1 without its callback, a `DOWN` alone, all constituents halted, two levels of parallel clauses | `tests/run/fail_deadlock_none.a68`, `tests/run/fail_down_alone.a68`, `tests/run/par_l4.a68`, `tests/run/fail_par_nested.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |

"Companion F §10 lists the tests for the other rules on callbacks": the repository's Companion F
(`spec/foreign_interface.md`) §10 is its table of diagnostics and lists no tests (F5). The record holds the rules on
callbacks that the Foundation names (Appendix A, A-48 to A-51) against the tests instead:

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| C1 | "a durable callback is a source of external events from its creation to its release" (A-48): H1 to H3 | `tests/ffi/deadlock_durable_waits.a68`, `tests/ffi/fail_deadlock_released.a68` | `check-testlists` | ref aot jit opt workers |
| C2 | "a jump or a failure that would leave a callback is held until the foreign call returns" (A-49): a jump, a failure, a stop, `fin`, from the routine and from constituents of a parallel clause inside it, on the user task and on a task | `tests/ffi/callbacks_pending.a68`, `tests/ffi/callbacks_failure.a68`, `tests/ffi/callbacks_failure_task.a68`, `tests/ffi/callbacks_stop.a68`, `tests/ffi/callbacks_par.a68`, `tests/ffi/callbacks_par_fail.a68`, `tests/ffi/callbacks_par_stop.a68`, `tests/ffi/callbacks_threads_held.a68` | `check-ffi` | ref aot jit opt workers |
| C3 | "the callbacks of that call yield a pending value meanwhile" (A-49): the pending part of the hole, zero without one, any unit | `tests/ffi/callbacks_pending.a68`, `tests/ffi/callbacks_pending_units.a68`, `tests/ffi/callbacks_durable.a68` | `check-ffi` | ref aot jit opt workers |
| C4 | "a callback from a thread the runtime does not know is elaborated as a logical task of its own" (A-50): served by the main thread at its polls and waits; its failure is the program's, its jump `F-scope`; such a thread runs no PA/68 code | `tests/ffi/callbacks_threads.a68`, `tests/ffi/callbacks_ticker.a68`, `tests/ffi/callbacks_served_fail.a68`, `tests/ffi/callbacks_served_jump.a68`, `tests/ffi/callbacks_threads_end.a68` | `check-ffi` | ref aot jit workers |
| C5 | "a program may declare the intrinsics `callback` and `release callback`" (A-51): declared and used; refused where they do not fit (`E-FFI-15`, `E-FFI-16`, an operation, inside a pure routine text); a release of what is no durable callback that lives | `tests/ffi/callbacks_durable.a68`, `tests/run/fail_callback_durable.a68`, `tests/run/fail_callback_operator.a68`, `tests/ffi/callbacks_durable_twice.a68`, `tests/ffi/callbacks_durable_bogus.a68`, `tests/ffi/callbacks_durable_called.a68` | `check-ffi`, `check-run`, `check-c`, `check-native-run`, `check-jit` | ref aot jit opt workers |

| Id | Item | Why no test |
|---|---|---|
| U3 | "of several outcomes for one return the first, the others discarded" (A-49) | in PA/68 a held outcome terminates the other constituents of a parallel clause inside the callback at once, and every later call of a callback of the same foreign call yields the pending value without running PA/68 code, so a second outcome for the same return does not arise (probed on every engine with a jump from one constituent and a failure in its sibling: the sibling never runs; F7) |
| U5 | "Companion F §10 lists the tests for the other rules on callbacks" | Companion F's §10 is its table of diagnostics and lists no tests, and no text of the owner's has such a list (F5); C1 to C5 hold A-48 to A-51 instead |

## Labels and completers in a module (Amendment 4, §4.10)

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| M1 | "a module whose prelude defines a label and one whose prelude contains a completer, each rejected with `E-SYN-54`": also a module of a range and one found by its name (a module compiled by itself, `tests/sep/refusals/labelled.a68`, is refused too: `sep-check.py` in `check-sep`) | `tests/mod/fail_module_labels.a68` | `check-lib`, `check-opt` | ref aot jit opt |
| M2 | "the same two for the postlude" | `tests/mod/fail_module_labels.a68` | `check-lib`, `check-opt` | ref aot jit opt |
| M3 | "a module whose prelude and postlude contain closed clauses, loop clauses and routine texts that define labels, contain completers and jump to those labels, which is accepted and elaborated as the Report specifies" | `tests/mod/module_clause_labels.a68` | `check-lib`, `check-opt` | ref aot jit opt |
| M4 | "Each code has a positive and a negative test" (§10.3.1): `E-SYN-54`, a label definition or a completer directly in a prelude or a postlude, refused, and the same in clauses and routine texts inside them, taken | `tests/mod/fail_module_labels.a68`, `tests/mod/module_clause_labels.a68` | `check-lib`, `check-opt` | ref aot jit opt |

## The declarers of the qualified modes (Amendment 4, §2.13.1)

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| Q1 | "`FUT [] INT` accepted in an identity declaration, as a formal parameter, in a cast, after `REF`, in a generator, in a variable declaration and in a mode declaration" (and in a module compiled by itself, `tests/sep/fut_formal`: `check-sep`) | `tests/run/fut_declarers.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q2 | "in each of those positions `FUT` followed by a declarer with bounds and by one with `FLEX`, directly and inside a structure, each rejected with `E-SYN-55`" (and in a module compiled by itself, `tests/sep/fut_formal_refused`: `check-sep`) | `tests/run/fail_fut_declarers.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q3 | "a mode indication whose declaration has bounds with an observable effect, after `FUT`, which is accepted and whose bounds are not elaborated on that account": in an identity declaration, a variable declaration and a generator | `tests/run/formal_deflex.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q4 | "`FUT STRING` and `FUT [] CHAR` used as one mode in an identity declaration, in a call and in operator identification"; operators of both spellings in nested ranges (and across a module compiled apart, `tests/sep/formal_ops`: `check-sep`) | `tests/run/formal_deflex.a68`, `tests/run/formal_spellings.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q5 | "a recursive mode with a flexible field and a `FUT` of itself": run (its deflexed mode in the mode table is the golden `tests/modes/formal_deflex_modes.modes` of `check-modes`) | `tests/run/formal_deflex.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q6 | "for `PURE PROC`, parameter and result declarers with bounds or `FLEX`, diagnosed as in the unqualified `PROC` also where the `PURE PROC` follows `FUT`": `E-MODE-137` for both, each line beside its `PROC` form | `tests/run/fail_pure_proc_declarers.a68`, `tests/run/fail_formal_flex.a68`, `tests/run/fail_declarer_bounds.a68`, `tests/run/fail_fut_declarers.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q7 | "`PURE PROC (STRING) STRING` and `PURE PROC ([] CHAR) [] CHAR` used as one mode": ascribed, relaxed, in a conformity clause | `tests/run/formal_deflex.a68`, `tests/run/formal_spellings.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q8 | "Each code has a positive and a negative test" (§10.3.1): `E-SYN-55`, bounds or `FLEX` after `FUT`, refused, and `FUT [] INT` in every position, taken | `tests/run/fail_fut_declarers.a68`, `tests/run/fut_declarers.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |

## The operators that widen an integral operand (Amendment 5, §9.1, §10.9)

The sizes the manifest declares (`spec/manifest.md` 2): `SHORT SHORT SHORT` (FP4) and `SHORT SHORT` (FP8), where
widening is not total, `SHORT` (binary32), the plain size (binary64), `LONG` and `LONG LONG` (the x87 format), where it
is. The forms: RR 10.2.3.3.o (`/` of two integers), 10.2.3.5.a to d (`+ - * /` and the six comparisons, both orders),
10.2.3.7.p, r, u, w (`+ - * /`, `=` and `/=` with a complex number, both orders), 10.2.3.11.n, o (`+:= -:= *:= /:=` of a
real and of a complex name): 41 at each size. `tests/run/mixed_forms.a68` and `tests/fp/mixed_forms_long.a68` print
every form beside the same formula with the integral operand widened by a cast (form/cast) for each class of operands;
the tests of X232 hold the rule at chosen operands. The first-stage interpreter computes `LONG` in binary64 (manifest
12): the `LONG` forms run on the compiled engines, the interactive engine and the interpreter that PA/68 built.

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| W1 | "each operator of RR 10.2.3.3.o, 10.2.3.5.a to d, 10.2.3.7.p, r, u, w and 10.2.3.11.n, o with integral operands that are values of the real mode of their size, with the yield of the operator for two reals or two complex numbers": FP4, FP8, binary32, binary64 (lines v) | `tests/run/mixed_forms.a68`, `tests/run/mixed_fp8_fp4.a68`, `tests/run/short_mixed_real.a68`, `tests/run/short_mixed_compl.a68`, `tests/run/mixed_real_int.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| W2 | "each operator of RR 10.2.3.3.o, 10.2.3.5.a to d, 10.2.3.7.p, r, u, w and 10.2.3.11.n, o with integral operands that are values of the real mode of their size, with the yield of the operator for two reals or two complex numbers": `LONG` and `LONG LONG` | `tests/fp/mixed_forms_long.a68`, `tests/fp/mixed_long_ints.a68` | `check-fp`, `check-testlists` | ref aot jit opt workers |
| W3 | "at each size where widening is total, integral operands that are not such values, with the yield of the same formula in which the operand is widened by a cast": binary32, binary64 (lines n) | `tests/run/mixed_forms.a68`, `tests/run/short_mixed_real.a68`, `tests/run/short_mixed_compl.a68`, `tests/run/mixed_real_int.a68`, `tests/run/long_int_widen.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| W4 | "at each size where widening is total, integral operands that are not such values, with the yield of the same formula in which the operand is widened by a cast": `LONG` and `LONG LONG` | `tests/fp/mixed_forms_long.a68`, `tests/fp/mixed_long_ints.a68` | `check-fp`, `check-testlists` | ref aot jit opt workers |
| W5 | "among them a sum and an equality that an integer taken exactly would decide otherwise": `SHORT` and the plain size (the example block's u, h and v; 2^53 + 1 against 2^53), `LONG` (2^64 + 1 against 2^64), and the sums of the lines n | `tests/run/widen_integral_example.a68`, `tests/run/real_int_compare.a68`, `tests/run/short_mixed_real.a68`, `tests/fp/mixed_long_ints.a68`, `tests/run/mixed_forms.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-fp`, `check-testlists` | ref aot jit opt workers |
| W6 | "at each size where widening is not total, a sum, a difference, a product and a quotient whose exact result rounded once differs from the result with the operand widened": FP8, FP4, both orders | `tests/run/mixed_fp8_fp4.a68`, `tests/run/mixed_forms.a68`, `tests/run/widen_integral_example.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| W7 | "a quotient of two integers likewise" | `tests/run/mixed_fp8_fp4.a68`, `tests/run/mixed_forms.a68`, `tests/run/widen_integral_example.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| W8 | "the six comparisons of a real with an integer that widens to it and does not equal it": FP8 (16.0 against 17, 448.0 against 463) and FP4 (4.0 against 5), both orders, beside the cast forms; the example block's e and f | `tests/run/mixed_fp8_fp4.a68`, `tests/run/widen_integral_example.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| W9 | "`=` and `/=` of a complex number with such an integer": FP8 and FP4, both orders (the lines z) | `tests/run/mixed_fp8_fp4.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| W10 | "every operator with an integral operand beyond `L max real` (an arithmetic result within the format": every form at FP8 and FP4 (lines b) | `tests/run/mixed_forms.a68`, `tests/run/mixed_fp8_fp4.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| W11 | "one beyond it, which is a real overflow": every form whose result can lie beyond the format, at FP8 and FP4, a program each | `tests/run/fail_beyond_fp*.a68`, `tests/run/fail_mixed_fp8_beyond.a68`, `tests/run/fail_mixed_fp4_beyond.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| W12 | "and a comparison, which is none)": the six comparisons and `=`, `/=` of a complex number, both orders | `tests/run/mixed_forms.a68`, `tests/run/mixed_fp8_fp4.a68`, `tests/run/widen_integral_example.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| W13 | "the assigning operators": of a real and of a complex name, at every size and in every class | `tests/run/mixed_forms.a68`, `tests/fp/mixed_forms_long.a68`, `tests/run/mixed_fp8_fp4.a68`, `tests/run/fail_mixed_fp4_beyond.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-fp`, `check-testlists` | ref aot jit opt workers |
| W14 | "for each of these the same formula with the operand widened by a cast, which yields what the Report defines or is a real overflow": the cast forms beside every form (form/cast) where the cast is within the format; a program for each kind of form where it is not (a real and a complex operand, a comparison and an equality, the assigning forms of a real and a complex name, the quotient of two integers, at FP8 and FP4), each failing at the cast | `tests/run/mixed_forms.a68`, `tests/run/mixed_fp8_fp4.a68`, `tests/run/fail_widen_integral_cast.a68`, `tests/run/fail_widen_cast_fp4.a68`, `tests/run/fail_cast_fp*.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| W15 | "The yields shall be the same bits in every configuration of §10.7": the forms in programs and in the bodies of `DPAR FOR` loops, by the host and by a device's text | `tests/run/mixed_forms.a68`, `tests/fp/mixed_forms_long.a68`, `tests/run/mixed_fp8_fp4.a68`, `tests/vec/bodies/body_short_mixed.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-fp`, `check-vec`, `check-testlists` | ref aot jit opt workers |
| W16 | "For the operators of §9.1 the inputs include, at each size, integral operands that are not values of the real mode of that size and, where widening is not total, integral operands beyond `L max real`" (§10.9): the forms in the bodies of `DPAR FOR` loops at every size (lines body) | `tests/run/mixed_forms.a68`, `tests/fp/mixed_forms_long.a68`, `tests/vec/bodies/body_short_mixed.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-fp`, `check-vec`, `check-testlists` | ref aot jit opt workers |

## Failures of several constituents, and a failure before `deadlock` (Amendment 1, §4.3)

The constituents of a parallel clause are fibers of the main thread that change only where one would halt at a `DOWN`,
at a parallel clause of their own and at a constituent's end (`doc/cabi.md`): a failure terminates the others before any
of them runs again, so of constituents that can each fail exactly one fails, the same one on every engine and at any
number of workers; the tests pin it, which is stricter than §10.4 asks of category 4 or 5 (F6).

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| P1 | "Exactly one of these failure outcomes becomes the program failure": two constituents that can each fail, of one parallel clause and of two nested ones | `tests/run/fail_par_two_fail.a68`, `tests/run/fail_par_two_clauses.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| P2 | "`DPAR` selects by index (§5.11.2), and still does so inside a constituent, where its outcome becomes that constituent's failure": two units that fail at once on several workers | `tests/run/fail_par_dpar_index.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| P3 | "After a failure, constituents halted at `DOWN` are terminated like any others, even if only the failed constituent could have released them": the failure is the program's, never `deadlock` | `tests/run/fail_par_fail_halted.a68`, `tests/run/fail_await_in_par.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| P4 | "`deadlock` is then the program failure, a single failure outcome however many tasks are blocked" | `tests/run/par_l4.a68`, `tests/run/fail_par_nested.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |

## Category 4 of §10.4, the entries the amendments added

Category 4's required check is "documented policy applied". No test carries a category: the harness compares every
engine's outcome with one golden (class, position and task path of a failure, the output bit for bit), so the tests of
these entries hold PA/68's documented policy as category 1 holds a uniquely determined behaviour, on every configuration
they run in.

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| K1 | "transput event not mended (§3.8)": the documented policy is `spec/manifest.md` 7's row (`F-event-not-mended`, status 1), held by the failure tests of E6 to E10 | `tests/transput/fail_not_mended_line.a68`, `tests/transput/fail_not_mended_lfe.a68`, `tests/transput/fail_pages_true.a68`, `tests/transput/fail_not_mended_format.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| K2 | "a program that waits while a durable callback exists (§4.3)": the documented policy is manifest 7's row for `deadlock` (no failure while one lives); the test passes where the program goes on when the callback is called, and fails where it reports `deadlock` or reaches the harness's time limit | `tests/ffi/deadlock_durable_waits.a68`, `tests/ffi/callbacks_ticker.a68` | `check-testlists`, `check-ffi` | ref aot jit opt workers |
| K3 | "a yield that depends on how §9.1 takes an integral operand at a size where widening is not total": the documented policy is manifest 6's S10 and 7's rows, held against the exact model's values | `tests/run/mixed_forms.a68`, `tests/run/mixed_fp8_fp4.a68`, `tests/run/fail_beyond_fp8_x_plus_k.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |

## Findings for the owner

The number F2 belongs to a finding that is settled (E19 to E21).

- F1. §3.8 counts "a character that cannot be converted on output (RR 10.3.3.1.b)" among the events the Report tests
  again. PA/68 has no conversion key, so no character fails to convert on output and the event never arises (U1).
- F3. §3.8 makes the call of `undefined` behind a format-end routine that returns `TRUE` without a new format the
  failure `event not mended`. PA/68 does so where nothing of the file changed (`fail_not_mended_format.a68`) and calls
  the Report's `undefined` (`F-transput`, "the format is exhausted") where the routine changed something
  (`fail_format_exhausted.a68`).
- F4. §3.8 counts "a character error on input" among the events the Report does not test again, where transput continues
  as the Report specifies. The Report asks the suggestion once more and calls `undefined` when it is not expected (RR
  10.3.3.2.a, the operator `!`; 10.3.5.2.b); PA/68 fails with `F-event-not-mended` there where nothing of the file
  changed (`fail_not_mended_char.a68`, `fail_not_mended_char_formatted.a68`) and with `F-transput` where something
  changed (`fail_char_suggestion.a68`, `fail_char_mood.a68`).
- F5. The Foundation refers to Companion F §5.6 (the hold of a jump or a failure until the foreign call returns; §4.3,
  §8.8, A-49) and to "Companion F §10" for the tests of the other rules on callbacks (§10.3). The repository's Companion
  F has no §5.6 (the rule stands in §4.4, "Outcomes that would leave through the C frames") and its §10 is its table of
  diagnostics; no text of the owner's in the workspace has that list of tests. The record holds A-48 to A-51 instead (C1
  to C5, U3).
- F6. Amendment 1 under PA/68's fibers: exactly one constituent ever fails, chosen by the order of the fibers, and two
  failures at once on several workers arise only inside a `DPAR`, which selects by index. The tests pin that outcome;
  §10.4 lets them accept any of the possible ones.
- F7. A-49's "of several outcomes for one return the first, the others discarded" does not arise in PA/68 (U3).
- Defect D1 (found by `tests/ffi/fail_deadlock_released_waiting.a68`): where a callback that a thread of the C library
  called releases the last durable callback while every task is halted, every engine fails with `F-deadlock`, but the
  compiled engines (through C, natively, the interactive engine) report it without an origin position, on the task path
  of the callback and with the message of a parallel clause, where the reference engines name the user task's `DOWN`:
  the failure outcomes were not equivalent (§5.11.1). Repaired by X242: the compiled runtime reports the user task's
  `DOWN` first, and the test runs on every engine and configuration of `check-testlists`.
