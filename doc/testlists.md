# The Foundation's test lists

`spec/foundation_specification.md` says in its section 10.3 which tests the rules of its amendments shall have, and
`spec/foreign_interface.md`, its companion F, in section 10.2 which tests the callbacks shall have.

This document names, for every item of those lists, the tests that hold it.

## Where to look

| Rule | Section |
|---|---|
| transput events reported as mended (Amendments 2, 6 and 8, §3.8) | [below](#transput-events-reported-as-mended) |
| a format that begins again (Amendment 7, §3.8) | [below](#a-format-that-begins-again) |
| `deadlock` with durable callbacks (Amendment 3, §4.3) | [below](#deadlock-with-durable-callbacks) |
| the callbacks (Companion F §10.2) | [below](#the-tests-of-the-callbacks) |
| the reserved words of the extensions (Amendment 6, §1.7) | [below](#the-reserved-words-of-the-extensions) |
| labels and completers in a module (Amendment 4, §4.10) | [below](#labels-and-completers-in-a-module) |
| the declarers of the qualified modes (Amendment 4, §2.13.1) | [below](#the-declarers-of-the-qualified-modes) |
| the operators that widen an integral operand (Amendment 5, §9.1, §10.9) | [below](#the-operators-that-widen-an-integral-operand) |
| standard routines qualified by their position (Amendment 8, §6.3) | [below](#standard-routines-qualified-by-their-position) |
| one failure of several constituents (Amendment 1, §4.3) | [below](#failures-of-several-constituents) |
| the entries of §10.4's category 4 | [below](#category-4-of-the-test-categories) |
| where PA/68 and the text differ | [Findings](#findings) |

§10.3 has no list for Amendment 1. Its rule is held here all the same.

## How to read the tables

| Column | What it holds |
|---|---|
| Item | the list's own words, as a quotation, and which part of the item the row holds |
| Tests | the tests that hold it; each says in its `COMMENT` what it shows |
| Run by | the targets of the whole check that run them |
| §10.7 | the configurations in which they run |

### The configurations

| Name | Configuration |
|---|---|
| `ref` | the reference interpreter |
| `aot` | the compiled engines, through C and natively |
| `jit` | the interactive engine |
| `opt` | with the optimiser |
| `workers` | with more workers than one |
| a dash | none is claimed |

### Items without a test

What no test can hold in PA/68 stands in a table of its own, with the reason.

### Where the expected outputs come from

They were worked out before the tests ran: by hand from the Report's routines and from the order in which the runtime
takes the constituents ([Parallel clauses](cabi/tasks.md#parallel-clauses)), and for the widening operators by an exact model in rational arithmetic.

## Transput events reported as mended

The rule applies to five events. The Report asks four of them again (RR 10.3.1.6.e to g, 10.3.3.1.a, 10.3.3.2.c): the
logical file end, the physical file end, the page end and the line end.

The fifth is the format end. There the Report calls `undefined` after a `TRUE` without a new format (RR 10.3.5.b), and
§3.8 makes that call the same failure.

### A routine that mends

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| E1 | "a routine that mends the condition and returns `TRUE`, after which transput continues": the logical end, of a book and of a stream that grows | `tests/transput/event_mended.a68`, `tests/transput/event_turns.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E2 | "a routine that mends the condition and returns `TRUE`, after which transput continues": the physical end | `tests/transput/establish_pages.a68`, `tests/transput/event_turns.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E3 | "a routine that mends the condition and returns `TRUE`, after which transput continues": the page end | `tests/transput/event_mended.a68`, `tests/transput/event_turns.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E4 | "a routine that mends the condition and returns `TRUE`, after which transput continues": the line end, in formatless output and input, in `check pos`, and for a number that does not fit its line | `tests/transput/event_mended.a68`, `tests/transput/event_turns.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E5 | "a routine that mends the condition and returns `TRUE`, after which transput continues": the format end, the routine giving another format | `tests/transput/event_mended.a68`, `tests/transput/format_restarts.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E12 | "a routine that returns `TRUE` many times in succession, each time after a change that leaves the condition standing, which is called every time": the four ends that are asked again | `tests/transput/event_turns.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E13 | "a book that another agent extends before the routine returns": a named pipe, and a terminal on which a line is typed after the end of the input | `tests/tools/mended-check.py` | `check-writes` | - |

In E12 the routine changes the position, the book or its logical end three times, and then mends. The line end is tried
in formatless output, in `check pos` and for a number.

In E13 the check itself is the writer of the pipe. It runs the four engines.

### A routine that changes nothing

E6 to E10 divide one item by event. Each holds that the failure comes at the first test after the return, without a
second call.

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| E6 | "a routine that returns `TRUE` having changed nothing, which yields a failure of class `event not mended`": the logical end, of a book and of a stream | `tests/transput/fail_not_mended_lfe.a68`, `tests/transput/fail_not_mended_stream.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E7 | "a routine that returns `TRUE` having changed nothing": the physical end, of a stream and of a named book under a format | `tests/transput/fail_pages_true.a68`, `tests/transput/fail_pages_true_formatted.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E8 | "a routine that returns `TRUE` having changed nothing": the page end | `tests/transput/fail_not_mended_page.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E9 | "a routine that returns `TRUE` having changed nothing": the line end in formatless output, in `check pos` and for a number | `tests/transput/fail_not_mended_line.a68`, `tests/transput/fail_not_mended_check_pos.a68`, `tests/transput/fail_not_mended_item.a68`, `tests/transput/fail_not_mended_term.a68`, `tests/transput/fail_not_mended_itself.a68`, `tests/transput/fail_not_mended_mood.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E10 | "at the first test after its return, without a second call": the format end | `tests/transput/fail_not_mended_format.a68`, `tests/transput/fail_not_mended_format_once.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E11 | "with equivalent failure outcomes (§5.11.1) in every configuration of §10.7": the tests of E6 to E10 | `tests/transput/fail_not_mended_lfe.a68`, `tests/transput/fail_not_mended_stream.a68`, `tests/transput/fail_pages_true.a68`, `tests/transput/fail_pages_true_formatted.a68`, `tests/transput/fail_not_mended_page.a68`, `tests/transput/fail_not_mended_line.a68`, `tests/transput/fail_not_mended_check_pos.a68`, `tests/transput/fail_not_mended_item.a68`, `tests/transput/fail_not_mended_format.a68`, `tests/transput/fail_not_mended_format_once.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E14 | "`on format end` returning `TRUE` without a new format": having changed nothing, and having changed something | `tests/transput/fail_not_mended_format.a68`, `tests/transput/fail_not_mended_format_once.a68`, `tests/transput/fail_format_exhausted.a68`, `tests/transput/fail_format_end_moved.a68`, `tests/transput/fail_format_end_read.a68`, `tests/transput/fail_format_end_closed.a68`, `tests/transput/fail_format_end_other_book.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |

- In E6 and E10 the routine counts its calls.
- In E14 the routine writes a character, moves the position, reads, closes the file, or gives it a book that has no
  format.
- E11 compares class, position and task path on every engine, with and without the optimiser, with one worker and with
  four.

### What counts as a change of the file

§3.8 says what the state of the file is. The failure comes where the routine leaves the whole of it unchanged.

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| E19 | "For the state of the file (§3.8) they shall include, for each part of it, a routine that changes that part alone, leaves the condition standing and returns `TRUE`, which is called again" | `tests/transput/event_turns.a68`, `tests/transput/event_mended.a68`, `tests/transput/event_view.a68`, `tests/transput/event_written.a68`, `tests/transput/event_given_other.a68`, `tests/transput/event_places.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E20 | "and for each of the following a routine that does that alone and returns `TRUE`, which yields the failure at the first test: an event routine given to the file again" | `tests/transput/fail_not_mended_itself.a68`, `tests/transput/fail_not_mended_given_elsewhere.a68`, `tests/transput/fail_not_mended_given_by_other.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E21 | "a position moved and taken back, and characters read with the position taken back": by `space` and `backspace`, by `set`, by reading a value | `tests/transput/fail_not_mended_moved.a68`, `tests/transput/fail_not_mended_read_char.a68`, `tests/transput/fail_not_mended_read_runs.a68`, `tests/transput/fail_not_mended_empty.a68`, `tests/transput/fail_not_mended_round.a68`, `tests/transput/fail_not_mended_flush.a68`, `tests/transput/fail_not_mended_flush_end.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E22 | "a terminator made again as it was, a mood of the file turned": the read, the write, the character and the binary mood, each alone | `tests/transput/fail_not_mended_term.a68`, `tests/transput/fail_not_mended_mood.a68`, `tests/transput/fail_not_mended_write_mood.a68`, `tests/transput/fail_not_mended_char_mood.a68`, `tests/transput/fail_not_mended_bin_mood.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |

The parts that E19 changes:

| Part | Test in `tests/transput` |
|---|---|
| the position, the book, the logical end | `event_turns.a68` |
| what is written, by every way it reaches the file | `event_written.a68` |
| the format, and the place reached in it | `event_mended.a68`, `event_places.a68` |
| the terminator | `event_mended.a68` |
| an event routine: another one, or the same text over another environ | `event_view.a68`, `event_given_other.a68` |

A conversion key given again is no change, and PA/68 has no second one: `fail_not_mended_conv.a68`.

- In E20 the routine is given by itself, at another place of the text, and by another routine.
- E21 also has a value that takes no room, a format brought to the same place again, and a transput of no values under
  it.

### A format that begins again

Behind `FALSE`, or without a routine, the format begins again. §3.8 compares its next end with the last one, for the
value that waits.

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| E23 | "For a format that begins again they shall include, each with a value waiting: a format that takes no value, with a routine that returns `FALSE` having changed nothing" | `tests/transput/fail_format_restart.a68`, `tests/transput/fail_format_empty.a68`, `tests/transput/fail_format_end_nested.a68`, `tests/transput/fail_format_end_left.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E24 | "and with no routine given, which fail at the second end without a second call" | `tests/transput/fail_format_no_picture.a68`, `tests/transput/fail_format_empty_default.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E25 | "a routine that returns `FALSE` many times, each time after a change of the file, which is called every time": the position, what is written, an event routine, the terminator | `tests/transput/format_end_changes.a68`, `tests/transput/binary_restarts.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E26 | "a routine that reads, takes the position back and returns `FALSE`, which fails at the second end": a character by `get`, also under an empty format, bytes by `get_bin` | `tests/transput/fail_format_restart_read.a68`, `tests/transput/fail_format_restart_moods.a68`, `tests/transput/fail_format_restart_read_bin.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E27 | "a routine that gives the file a format that takes no value either and returns `FALSE`, which is called again" | `tests/transput/format_end_changes.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E28 | "values that take no room in the book, each of which meets the end of the format anew": on output and on input | `tests/transput/event_paths.a68`, `tests/transput/format_end_left.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E29 | "and a routine that ends in a jump, followed by a transput that meets the same end, for which the routine is called again": also out of a replicator and out of the line-end routine | `tests/transput/format_end_left.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |

- E23 has a literal, the empty picture, a value that a routine of the format transputs before the second end, and an end
  that a jump has left before.
- In E23, E25, E26, E27 and E29 the routine counts its calls. In E26 `get_bin` leaves the file in the binary mood at the
  first call, which is a change, and at the second none.
- `tests/repl/format_end_left.in`, `format_end_read.in` and `format_end_moods.in` have the jump and the reading in a
  session.

### Events that the Report does not test again

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| E15 | "each event that the Report does not test again": `on value error`; the name keeps its value, and the routine is called once | `tests/transput/event_mended.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E16 | "each event that the Report does not test again": a character error on input, mended, and with a suggestion that is not expected | `tests/transput/event_mended.a68`, `tests/transput/fail_char_unexpected.a68`, `tests/transput/fail_char_unexpected_formatted.a68`, `tests/transput/fail_char_suggestion.a68`, `tests/transput/fail_char_mood.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| E17 | "each event that the Report does not test again": the logical end reached by `set`; the routine changes nothing, and the transput goes on | `tests/transput/pages.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |

In E16 the Report leaves such a suggestion undefined. So it is `F-transput`, whether the routine changed something or
not.

### The origin position

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| E18 | "The origin position is that of the call of the transput or layout routine during which the event arose; the message names the event and the position in the file." (§3.8) | `tests/transput/fail_origin_print.a68`, `tests/transput/fail_origin_write.a68`, `tests/transput/fail_origin_printf.a68`, `tests/transput/fail_origin_read.a68`, `tests/transput/fail_origin_readf.a68`, `tests/transput/fail_origin_value.a68`, `tests/transput/fail_origin_format_unit.a68`, `tests/transput/fail_origin_format_outer.a68`, `tests/transput/fail_origin_jump_program.a68`, `tests/transput/fail_origin_jump_routine.a68`, `tests/transput/fail_origin_par.a68`, `tests/transput/fail_origin_blocking.a68`, `tests/transput/fail_origin_op_space.a68`, `tests/transput/fail_origin_op_page.a68`, `tests/transput/fail_origin_op_inner.a68`, `tests/transput/fail_origin_op_stale.a68`, `tests/transput/fail_origin_bound_plain.a68`, `tests/transput/fail_origin_bound_thunk.a68`, `tests/transput/fail_origin_second_name.a68`, `tests/transput/fail_origin_own_routine.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |

The tests of E18 make the call in each of these ways:

- by `print`, `write`, `printf`, `read` and `readf`;
- through a routine variable, a second name of a routine, a routine of the program's, and an operator that is a transput
  routine;
- inside a routine of a format, with the `putf` around it;
- where an event routine is left by a jump, to the program and into an outer event routine;
- in a constituent halted at `DOWN`, and in one inside a call of a C function marked `BLOCKING`;
- where a jump leaves the bound of a mode.

The tests of E6 to E10 compare their positions exactly too.

### Items that no test can hold

| Id | Item | Why no test |
|---|---|---|
| U1 | "a character that cannot be converted on output (RR 10.3.3.1.b)" | Under the one conversion key that PA/68 has, every character is written as it is ([transput.md](transput.md)). So the event does not arise |
| U2 | "each time after a change that leaves the condition standing": the format end | The Report does not ask the format end again behind a `TRUE` (RR 10.3.5.b). So a routine that changes something and gives no format is called once: E14 |

## `deadlock` with durable callbacks

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| H1 | "a program all of whose logical tasks are blocked while a durable callback exists, which waits and continues when foreign code calls it": the user task, two constituents, and a later input of a session | `tests/ffi/deadlock_durable_waits.a68`, `tests/ffi/callbacks_ticker.a68`, `tests/ffi/sessions/callbacks_down_later.in` | `check-testlists`, `check-ffi` | ref aot jit opt workers |
| H2 | "the same program after the release of its last durable callback, which fails with `deadlock`": halted after the release, and halted when the callback releases itself | `tests/ffi/fail_deadlock_released.a68`, `tests/ffi/fail_deadlock_released_waiting.a68` | `check-testlists` | ref aot jit opt workers |
| H3 | "a program without durable callbacks, whose outcome is unchanged": a `DOWN` alone, all constituents halted, and two levels of parallel clauses | `tests/run/fail_deadlock_none.a68`, `tests/run/fail_down_alone.a68`, `tests/run/par_l4.a68`, `tests/run/fail_par_nested.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |

In H1 a thread of the C library calls the callback, which raises the semaphores. H3 has the same program without its
callback too.

### The other rules on callbacks

The Foundation names them in its Appendix A, A-48 to A-51.

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| C1 | "a durable callback is a source of external events from its creation to its release" (A-48): H1 to H3 | `tests/ffi/deadlock_durable_waits.a68`, `tests/ffi/fail_deadlock_released.a68` | `check-testlists` | ref aot jit opt workers |
| C2 | "a jump or a failure that would leave a callback is held until the foreign call returns" (A-49): a jump, a failure, `stop` and `fin`, on the user task and on a task | `tests/ffi/callbacks_pending.a68`, `tests/ffi/callbacks_failure.a68`, `tests/ffi/callbacks_failure_task.a68`, `tests/ffi/callbacks_stop.a68`, `tests/ffi/callbacks_par.a68`, `tests/ffi/callbacks_par_fail.a68`, `tests/ffi/callbacks_par_stop.a68`, `tests/ffi/callbacks_threads_held.a68` | `check-ffi` | ref aot jit opt workers |
| C3 | "the callbacks of that call yield a pending value meanwhile" (A-49): the pending part of the hole, zero without one, and any unit | `tests/ffi/callbacks_pending.a68`, `tests/ffi/callbacks_pending_units.a68`, `tests/ffi/callbacks_durable.a68` | `check-ffi` | ref aot jit opt workers |
| C4 | "a callback from a thread the runtime does not know is elaborated as a logical task of its own" (A-50) | `tests/ffi/callbacks_threads.a68`, `tests/ffi/callbacks_ticker.a68`, `tests/ffi/callbacks_served_fail.a68`, `tests/ffi/callbacks_served_jump.a68`, `tests/ffi/callbacks_threads_end.a68` | `check-ffi` | ref aot jit workers |
| C5 | "a program may declare the intrinsics `callback` and `release callback`" (A-51): declared and used, and refused where they do not fit | `tests/ffi/callbacks_durable.a68`, `tests/run/fail_callback_durable.a68`, `tests/run/fail_callback_operator.a68`, `tests/ffi/callbacks_durable_twice.a68`, `tests/ffi/callbacks_durable_bogus.a68`, `tests/ffi/callbacks_durable_called.a68` | `check-ffi`, `check-run`, `check-c`, `check-native-run`, `check-jit` | ref aot jit opt workers |
| C6 | "Companion F §10 lists the tests for the other rules on callbacks": every item of its lists has a row [below](#the-tests-of-the-callbacks) | `tests/ffi/callbacks*.a68` | `check-ffi`, `check-testlists` | ref aot jit opt workers |

- In C2 the outcome comes from the routine, and from constituents of a parallel clause inside it.
- In C4 the main thread serves the callback at its polls and waits. Its failure is the program's, its jump is `F-scope`,
  and the foreign thread runs no PA/68 code.
- C5 has `E-FFI-15`, `E-FFI-16`, an operation, and a pure routine text. It also releases what is no durable callback
  that lives.

### Items about callbacks that no test can hold

| Id | Item | Why no test |
|---|---|---|
| U3 | "of several outcomes for one return the first, the others discarded" (A-49) | A held outcome ends the other constituents of the callback at once, and later callbacks of that foreign call run no PA/68 code. So there is no second outcome |

`tests/ffi/callbacks_first_outcome.a68` tries U3 on every engine, with a jump from one constituent and a failure in its
sibling: the sibling never runs.

## The tests of the callbacks

Companion F lists them in its section 10.2. The headings are those of its lists.

A held outcome is shown by the C function itself: behind the callback it writes a line by a write of its own, and the
program's outcome comes after it.

### A routine given to a call

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B1 | "a routine that the function calls once and one that it calls many times, whose results the function uses" | `tests/ffi/callbacks.a68`, `tests/ffi/callbacks_more.a68` | `check-ffi` | ref aot jit opt workers |
| B2 | "parameters and results of every class of the platform's convention" | `tests/ffi/callbacks.a68`, `tests/ffi/callbacks_more.a68` | `check-ffi` | ref aot jit opt workers |
| B3 | "a name that C gives, read and written by the routine" | `tests/ffi/callbacks.a68`, `tests/ffi/callbacks_more.a68` | `check-ffi` | ref aot jit opt workers |
| B4 | "such a name kept beyond the callback, which fails with `F-scope`, whether it names C's storage or storage the call was lent": also what is made from it; the program's own name of that storage stays | `tests/ffi/callbacks_scope.a68`, `tests/ffi/callbacks_name_kept.a68`, `tests/ffi/callbacks_name_rowed.a68`, `tests/ffi/callbacks_name_element.a68`, `tests/ffi/callbacks_name_field.a68`, `tests/ffi/sessions/names_made.in`, `tests/ffi/callbacks_name_own.a68` | `check-ffi` | ref aot jit opt |
| B5 | "two names of one storage, which are one name" | `tests/ffi/callbacks_alias.a68`, `tests/ffi/callbacks_names_one.a68` | `check-ffi` | ref aot jit opt |
| B6 | "a truth value that C passes as another byte than 0 or 1, by itself and as a field of a structure" | `tests/ffi/callbacks_more.a68`, `tests/ffi/callbacks_truths.a68` | `check-ffi` | ref aot jit opt |

### A trampoline called in the wrong place

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B7 | "one that C calls after its call has returned, which ends the process with the diagnostic" | `tests/ffi/callbacks_kept.a68`, `tests/ffi/callbacks_quarantine.a68` | `check-ffi` | ref aot jit opt |
| B8 | "one that C calls from another constituent, from another task's call or on a worker, which ends the process with the same diagnostic" | `tests/ffi/callbacks_other_fiber.a68`, `tests/ffi/callbacks_other_task.a68`, `tests/ffi/callbacks_other_worker.a68` | `check-ffi` | ref aot jit opt workers |

### Durable trampolines

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B9 | "one that C calls during a later call" | `tests/ffi/callbacks_durable.a68` | `check-ffi` | ref aot jit opt workers |
| B10 | "one whose routine's environ has ended, which fails with `F-scope` at the call" | `tests/ffi/callbacks_durable_ended.a68` | `check-ffi` | ref aot jit opt |
| B11 | "one that C calls after its release, which ends the process with the diagnostic" | `tests/ffi/callbacks_durable_called.a68` | `check-ffi` | ref aot jit opt |
| B12 | "one released while a call of it is on its way, which runs the routine it called" | `tests/ffi/callbacks_on_its_way.a68`, `tests/ffi/callbacks_threads_release.a68`, `tests/ffi/callbacks_retire_queued.a68` | `check-ffi` | ref aot jit opt workers |
| B13 | "a release of a handle released already, of one made by no `callback` and of the trampoline of a call, each `F-implementation`" | `tests/ffi/callbacks_durable_twice.a68`, `tests/ffi/callbacks_durable_bogus.a68`, `tests/ffi/callbacks_durable_self.a68` | `check-ffi` | ref aot jit opt |
| B14 | "a handle released already whose release, after more than 1024 other trampolines have ended, still names no other" | `tests/ffi/callbacks_stale_release.a68` | `check-ffi` | ref aot jit opt |
| B15 | "one that a task calls: with a pure routine, which runs, and with another, which fails with `F-implementation` at that call" | `tests/ffi/callbacks_durable.a68`, `tests/ffi/callbacks_durable_task.a68` | `check-ffi` | ref aot jit opt workers |

### Outcomes held until the foreign call returns

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B16 | "a jump, a failure and a stop out of a callback of the user task" | `tests/ffi/callbacks_pending.a68`, `tests/ffi/callbacks_failure.a68`, `tests/ffi/callbacks_stop.a68` | `check-ffi` | ref aot jit opt workers |
| B17 | "a failure out of a callback of a task of a deterministic body" | `tests/ffi/callbacks_failure_task.a68` | `check-ffi` | ref aot jit opt |
| B18 | "a jump, a failure and a stop of a constituent of a parallel clause inside the callback" | `tests/ffi/callbacks_par.a68`, `tests/ffi/callbacks_par_fail.a68`, `tests/ffi/callbacks_par_stop.a68` | `check-ffi` | ref aot jit opt |
| B19 | "a jump to `fin` and a stop that revokes, whose postludes run behind the call's return" | `tests/ffi/callbacks_fin.a68`, `tests/ffi/callbacks_stop_revoke.a68` | `check-ffi` | ref aot jit opt |

### What else meets a held outcome

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B20 | "a stop that writes the books, which are written behind the call's return": C sees the book's file empty behind the callback | `tests/ffi/callbacks_stop_book.a68` | `check-testlists` | ref aot jit opt workers |
| B21 | "the callbacks that C calls while the outcome waits, which run no PA/68 code" | `tests/ffi/callbacks_pending.a68`, `tests/ffi/callbacks_pending_each.a68` | `check-testlists`, `check-ffi` | ref aot jit opt workers |
| B22 | "a jump that leads through two foreign calls and waits at each" | `tests/ffi/callbacks_two_calls.a68` | `check-testlists` | ref aot jit opt workers |
| B23 | "two constituents that would both leave the callback: the outcome is the first one's, and nothing of the other's shows": a jump before a failure, and two jumps | `tests/ffi/callbacks_first_outcome.a68` | `check-testlists` | ref aot jit opt workers |

### The pending value

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B24 | "zeros where the hole has no pending part, for a routine that yields a scalar and for one that yields a structure" | `tests/ffi/callbacks_pending.a68`, `tests/ffi/callbacks_pending_each.a68` | `check-testlists`, `check-ffi` | ref aot jit opt workers |
| B25 | "the value of a pending part, for one routine parameter and for each of several" | `tests/ffi/callbacks_pending.a68`, `tests/ffi/callbacks_pending_each.a68` | `check-testlists`, `check-ffi` | ref aot jit opt workers |
| B26 | "the value of the pending part of `callback`, while an outcome of a durable trampoline's routine is held" | `tests/ffi/callbacks_durable.a68` | `check-ffi` | ref aot jit opt workers |
| B27 | "a formula, a closed clause and a choice clause as the unit of a pending part" | `tests/ffi/callbacks_pending_units.a68` | `check-ffi` | ref aot jit opt |
| B28 | "every pending part that does not fit, rejected with `E-FFI-16`" | `tests/run/fail_callback_modes.a68`, `tests/run/fail_callback_durable.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |

### Threads of foreign code

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B29 | "a callback that a thread the runtime does not know calls, served at a poll of the program and where the program waits" | `tests/ffi/callbacks_threads.a68`, `tests/ffi/callbacks_ticker.a68`, `tests/ffi/callbacks_read_wait.a68` | `check-ffi` | ref aot jit opt workers |
| B30 | "a failure in such a callback, which is a program failure" | `tests/ffi/callbacks_served_fail.a68` | `check-ffi` | ref aot jit workers |
| B31 | "a jump out of such a callback, which fails with `F-scope`" | `tests/ffi/callbacks_served_jump.a68` | `check-ffi` | ref aot jit workers |
| B32 | "such a callback that halts at a `DOWN`, and one whose own call is marked `BLOCKING`, which go on at the next poll or wait" | `tests/ffi/callbacks_served_down.a68`, `tests/ffi/callbacks_served_blocking.a68`, `tests/ffi/callbacks_served_turns.a68` | `check-ffi` | ref aot jit opt workers |
| B33 | "a trampoline of a call that has returned while the request waited, which ends the process with the diagnostic" | `tests/ffi/callbacks_on_its_way_call.a68` | `check-ffi` | ref aot jit opt workers |

### Threads of calls marked `BLOCKING`, and output

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B34 | "a callback on the helper thread of a constituent's call marked `BLOCKING`, which runs in that constituent" | `tests/ffi/callbacks_threads_par.a68`, `tests/ffi/callbacks_threads_held.a68` | `check-ffi` | ref aot jit opt workers |
| B35 | "what a callback has written, which is written out before its thread goes on" | `tests/ffi/callbacks_order_out.a68` | `check-ffi` | ref aot jit opt workers |

### Cancellation

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B36 | "a task cancelled while its routine runs inside the function, which comes to the routine's end and is cancelled at the call's return" | `tests/ffi/callbacks_cancel.a68` | `check-ffi` | aot opt workers |
| B37 | "the tasks that such a routine creates meanwhile, which come to their ends" | `tests/ffi/callbacks_cancel_values.a68` | `check-ffi` | aot opt workers |
| B38 | "a group begun inside a callback, one unit of which fails, which its own outcome cancels": on the task of a future | `tests/ffi/callbacks_group_fails.a68` | `check-testlists` | ref aot jit opt workers |

### Sessions

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B39 | "an input that fails while threads of foreign code call back, which answers them with the pending value" | `tests/ffi/sessions/callbacks_fail_served.in`, `tests/ffi/sessions/callbacks_fail_blocking.in` | `check-ffi` | jit |
| B40 | "a request that comes between two inputs, which a later input's poll or wait serves" | `tests/ffi/sessions/callbacks_between.in` | `check-ffi` | jit |
| B41 | "an input that fails while a constituent is halted inside a callback, whose function returns before the failure is told" | `tests/ffi/sessions/callbacks_left_inside.in` | `check-ffi` | jit |

### Declarations

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B42 | "`callback` and `release callback` declared for several signatures and used" | `tests/ffi/callbacks_durable.a68`, `tests/ffi/sessions/durable_signatures.in` | `check-ffi` | ref aot jit opt workers |
| B43 | "each of the two in another shape, an operation declaration among them, rejected with `E-FFI-15`" | `tests/run/fail_callback_durable.a68`, `tests/run/fail_callback_operator.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |
| B44 | "another intrinsic in a program, rejected with `E-FFI-8`" | `tests/run/fail_callback_durable.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |
| B45 | "a routine that takes a row and one that yields a name, given to a C function, rejected with `E-FFI-2`" | `tests/run/fail_callback_modes.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |
| B46 | "a routine that is not pure, given to a hole marked `PURE`, rejected with `E-FFI-14`" | `tests/run/fail_callback_modes.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |

## The reserved words of the extensions

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| N1 | "a program that declares them as mode indications, operators and priorities, accepted in the Report profile and rejected with `E-SYN-53` in the extended profile": each of the seven words | `tests/run/report_words.a68`, `tests/run/report_profile.a68`, `tests/run/fail_reserved_words.a68`, `tests/run/fail_vec_reserved.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| N2 | "and a module that declares one of them and publishes it, rejected with `E-SYN-53` in its own text both where it is compiled for itself and where it is compiled with a program that accesses it" | `tests/mod/fail_reserved_applied.a68`, `tests/mod/fail_reserved_unapplied.a68` | `check-lib`, `check-opt` | ref aot jit opt |
| N3 | "whether or not any text applies the word": found by a program that applies it, and by one that applies none of the seven | `tests/mod/fail_reserved_applied.a68`, `tests/mod/fail_reserved_unapplied.a68` | `check-lib`, `check-opt` | ref aot jit opt |

`check-sep` runs the rest, `tests/sep/reserved_words`: the module compiled for itself, and an interface made before a
word was reserved.

## Labels and completers in a module

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| J1 | "a module whose prelude defines a label and one whose prelude contains a completer, each rejected with `E-SYN-54`": also a module of a range, and one found by its name | `tests/mod/fail_module_labels.a68` | `check-lib`, `check-opt` | ref aot jit opt |
| J2 | "the same two for the postlude" | `tests/mod/fail_module_labels.a68` | `check-lib`, `check-opt` | ref aot jit opt |
| J3 | "a module whose prelude and postlude contain closed clauses, loop clauses and routine texts that define labels, contain completers and jump to those labels, which is accepted and elaborated as the Report specifies" | `tests/mod/module_clause_labels.a68` | `check-lib`, `check-opt` | ref aot jit opt |
| J4 | "Each code has a positive and a negative test" (§10.3.1): `E-SYN-54`, directly in a prelude or a postlude, and the same in clauses and routine texts inside them, taken | `tests/mod/fail_module_labels.a68`, `tests/mod/module_clause_labels.a68` | `check-lib`, `check-opt` | ref aot jit opt |

A module compiled by itself is refused too: `tests/sep/refusals/labelled.a68`, run by `check-sep`.

## The declarers of the qualified modes

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| Q1 | "`FUT [] INT` accepted in an identity declaration, as a formal parameter, in a cast, after `REF`, in a generator, in a variable declaration and in a mode declaration" | `tests/run/fut_declarers.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q2 | "in each of those positions `FUT` followed by a declarer with bounds and by one with `FLEX`, directly and inside a structure, each rejected with `E-SYN-55`" | `tests/run/fail_fut_declarers.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q3 | "a mode indication whose declaration has bounds with an observable effect, after `FUT`, which is accepted and whose bounds are not elaborated on that account" | `tests/run/formal_deflex.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q4 | "`FUT STRING` and `FUT [] CHAR` used as one mode in an identity declaration, in a call and in operator identification": also in nested ranges | `tests/run/formal_deflex.a68`, `tests/run/formal_spellings.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q5 | "a recursive mode with a flexible field and a `FUT` of itself" | `tests/run/formal_deflex.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q6 | "for `PURE PROC`, parameter and result declarers with bounds or `FLEX`, diagnosed as in the unqualified `PROC` also where the `PURE PROC` follows `FUT`" | `tests/run/fail_pure_proc_declarers.a68`, `tests/run/fail_formal_flex.a68`, `tests/run/fail_declarer_bounds.a68`, `tests/run/fail_fut_declarers.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q7 | "`PURE PROC (STRING) STRING` and `PURE PROC ([] CHAR) [] CHAR` used as one mode": ascribed, relaxed, and in a conformity clause | `tests/run/formal_deflex.a68`, `tests/run/formal_spellings.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q8 | "Each code has a positive and a negative test" (§10.3.1): `E-SYN-55`, bounds or `FLEX` after `FUT`, and `FUT [] INT` in every position, taken | `tests/run/fail_fut_declarers.a68`, `tests/run/fut_declarers.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |

- Q3 has an identity declaration, a variable declaration and a generator.
- Q5 runs the program. The mode itself is the golden `tests/modes/formal_deflex_modes.modes` of `check-modes`.
- Q6 gets `E-MODE-137`, and has the `PROC` form beside each line.

### In modules compiled by themselves

`check-sep` runs these beside the tests of the table:

| Row | Test |
|---|---|
| Q1 | `tests/sep/fut_formal` |
| Q2 | `tests/sep/fut_formal_refused` |
| Q4 | `tests/sep/formal_ops` |

## The operators that widen an integral operand

### The sizes

`spec/manifest.md` 2 declares them.

| Size | Format | Is widening total? |
|---|---|---|
| `SHORT SHORT SHORT` | FP4 | no |
| `SHORT SHORT` | FP8 | no |
| `SHORT` | binary32 | yes |
| the plain size | binary64 | yes |
| `LONG`, `LONG LONG` | the x87 format | yes |

### The forms

There are 41 at each size:

| Forms | RR |
|---|---|
| `/` of two integers | 10.2.3.3.o |
| `+ - * /` and the six comparisons with a real, both orders | 10.2.3.5.a to d |
| `+ - * /`, `=` and `/=` with a complex number, both orders | 10.2.3.7.p, r, u, w |
| `+:= -:= *:= /:=` of a real and of a complex name | 10.2.3.11.n, o |

`tests/run/mixed_forms.a68` and `tests/fp/mixed_forms_long.a68` print every form beside the same formula with the
operand widened by a cast.

#### The lines of their outputs

A line begins with the size: `4` for FP4, `8` for FP8, `s`, `p`, `l` and `ll` for binary32, binary64 and the two `LONG`
sizes. The second word names the class of the operands, which the tables below use:

| Class | The integral operands |
|---|---|
| `v` | are values of the real mode of their size |
| `n` | are no such values |
| `b` | lie beyond `L max real`; at FP4 and FP8 alone |
| `body`, `cbody` | the forms in the body of a `DPAR FOR`, with a real and with a complex result |

`tests/run/mixed_fp8_fp4.a68` puts the class first, as in `v8`. Its lines `z` compare a complex number with an integer.

#### Where they run

The interpreter of the bootstrap stage computes `LONG` in binary64. So the `LONG` forms run on the compiled engines, the
interactive engine and the interpreter that PA/68 built.

### Operands that the real mode has

I1 and I2 divide one item by size.

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| I1 | "each operator of RR 10.2.3.3.o, 10.2.3.5.a to d, 10.2.3.7.p, r, u, w and 10.2.3.11.n, o": FP4, FP8, binary32, binary64 (lines v) | `tests/run/mixed_forms.a68`, `tests/run/mixed_fp8_fp4.a68`, `tests/run/short_mixed_real.a68`, `tests/run/short_mixed_compl.a68`, `tests/run/mixed_real_int.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| I2 | "with integral operands that are values of the real mode of their size, with the yield of the operator for two reals or two complex numbers": `LONG` and `LONG LONG` | `tests/fp/mixed_forms_long.a68`, `tests/fp/mixed_long_ints.a68` | `check-fp`, `check-testlists` | ref aot jit opt workers |

### Sizes where widening is total

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| I3 | "at each size where widening is total, integral operands that are not such values, with the yield of the same formula in which the operand is widened by a cast": binary32, binary64 (lines n) | `tests/run/mixed_forms.a68`, `tests/run/short_mixed_real.a68`, `tests/run/short_mixed_compl.a68`, `tests/run/mixed_real_int.a68`, `tests/run/long_int_widen.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| I4 | "at each size where widening is total, integral operands that are not such values, with the yield of the same formula in which the operand is widened by a cast": `LONG` and `LONG LONG` | `tests/fp/mixed_forms_long.a68`, `tests/fp/mixed_long_ints.a68` | `check-fp`, `check-testlists` | ref aot jit opt workers |
| I5 | "among them a sum and an equality that an integer taken exactly would decide otherwise": `SHORT`, the plain size and `LONG` | `tests/run/widen_integral_example.a68`, `tests/run/real_int_compare.a68`, `tests/run/short_mixed_real.a68`, `tests/fp/mixed_long_ints.a68`, `tests/run/mixed_forms.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-fp`, `check-testlists` | ref aot jit opt workers |

I5 compares 2^53 + 1 with 2^53 at the plain size, and 2^64 + 1 with 2^64 at `LONG`.

### Sizes where widening is not total

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| I6 | "at each size where widening is not total, a sum, a difference, a product and a quotient whose exact result rounded once differs from the result with the operand widened": both orders | `tests/run/mixed_fp8_fp4.a68`, `tests/run/mixed_forms.a68`, `tests/run/widen_integral_example.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| I7 | "a quotient of two integers likewise" | `tests/run/mixed_fp8_fp4.a68`, `tests/run/mixed_forms.a68`, `tests/run/widen_integral_example.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| I8 | "the six comparisons of a real with an integer that widens to it and does not equal it": 16.0 and 17, 448.0 and 463 at FP8, 4.0 and 5 at FP4 | `tests/run/mixed_fp8_fp4.a68`, `tests/run/widen_integral_example.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| I9 | "`=` and `/=` of a complex number with such an integer": both orders (lines z) | `tests/run/mixed_fp8_fp4.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| I10 | "every operator with an integral operand beyond `L max real` (an arithmetic result within the format": every form (lines b) | `tests/run/mixed_forms.a68`, `tests/run/mixed_fp8_fp4.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| I11 | "one beyond it, which is a real overflow": every form whose result can lie beyond the format, a program each | `tests/run/fail_beyond_fp*.a68`, `tests/run/fail_mixed_fp8_beyond.a68`, `tests/run/fail_mixed_fp4_beyond.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| I12 | "and a comparison, which is none)": the six comparisons, and `=` and `/=` of a complex number, both orders | `tests/run/mixed_forms.a68`, `tests/run/mixed_fp8_fp4.a68`, `tests/run/widen_integral_example.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |

### Every size

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| I13 | "the assigning operators": of a real and of a complex name, in every class | `tests/run/mixed_forms.a68`, `tests/fp/mixed_forms_long.a68`, `tests/run/mixed_fp8_fp4.a68`, `tests/run/fail_mixed_fp4_beyond.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-fp`, `check-testlists` | ref aot jit opt workers |
| I14 | "for each of these the same formula with the operand widened by a cast, which yields what the Report defines or is a real overflow" | `tests/run/mixed_forms.a68`, `tests/run/mixed_fp8_fp4.a68`, `tests/run/fail_widen_integral_cast.a68`, `tests/run/fail_widen_cast_fp4.a68`, `tests/run/fail_cast_fp*.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| I15 | "The yields shall be the same bits in every configuration of §10.7": in programs and in the bodies of `DPAR FOR`, by the host and by a device's text | `tests/run/mixed_forms.a68`, `tests/fp/mixed_forms_long.a68`, `tests/run/mixed_fp8_fp4.a68`, `tests/vec/bodies/body_short_mixed.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-fp`, `check-vec`, `check-testlists` | ref aot jit opt workers |
| I16 | "For the operators of §9.1 the inputs include, at each size, integral operands that are not values of the real mode of that size" (§10.9): in the bodies of `DPAR FOR` (lines body) | `tests/run/mixed_forms.a68`, `tests/fp/mixed_forms_long.a68`, `tests/vec/bodies/body_short_mixed.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-fp`, `check-vec`, `check-testlists` | ref aot jit opt workers |

- I14 stands beside every form where the cast is within the format. Where it is not, each kind of form has a program
  that fails at the cast.
- I16 has integral operands beyond `L max real` too, where widening is not total.

## Standard routines qualified by their position

The identifier of a standard routine that a pure routine may call is a `PURE PROC` where a routine text in its place would
be one, with exactly the routine's own parameters and result (§6.3).

### What is accepted

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| Y1 | "`sqrt` where a `PURE PROC (REAL) REAL` is required, as an actual parameter, as the source of an identity declaration, of a variable declaration and of an assignation" | `tests/run/std_positions.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| Y2 | "as a unit of a row display and as the result of a routine, where a call of the value yields what a call of `sqrt` yields": and of the other functions of RR 10.2.3.12 | `tests/run/std_positions.a68`, `tests/lib/map_standard.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-lib` | ref aot jit opt |
| Y3 | "`whole` where a `PURE PROC` mode with exactly its parameter and result modes is required": with the prelude's indication for the union and with one of the program's own | `tests/run/std_positions.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| Y4 | "`sqrt` so qualified inside a deterministic body and inside a pure routine text, without `E-CAP-1`" | `tests/run/std_positions.a68`, `tests/lib/map_standard.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-lib` | ref aot jit opt |

### What is rejected

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| Y5 | "As rejected with `E-MODE-3`: `s` after `PROC (REAL) REAL s = sqrt`; `random`; a routine `sqrt` that the program declares itself" | `tests/run/fail_std_positions.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| Y6 | "`whole` where a `PURE PROC (INT, INT) STRING` is required, beside the wrapper, which is accepted there" | `tests/run/fail_std_positions.a68`, `tests/run/std_positions.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |

### What is unchanged

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| Y7 | "`sqrt` united into a union that has both `PURE PROC (REAL) REAL` and `PROC (REAL) REAL`, which contains the `PROC` constituent" | `tests/run/std_positions.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| Y8 | "`sqrt` where a union with the `PURE PROC` constituent alone is required, rejected as a routine text there is" | `tests/run/fail_std_positions.a68`, `tests/run/fail_text_positions.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| Y9 | "`sqrt` as the operand of an operator with a `PROC (REAL) REAL` operand" | `tests/run/std_positions.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| Y10 | "a balanced operand with a `PURE PROC` alternative and `sqrt`, for an operator declared with a `PROC (REAL) REAL` operand and with a `PURE PROC (REAL) REAL` operand, which identifies the first as before" | `tests/run/std_positions.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| Y11 | "and for an operator declared with the `PURE PROC` operand alone, where `sqrt` is qualified" | `tests/run/std_positions.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |

- `check-purity` has every routine of the classification as a value, in its own modes and in others.
- For Y8 the second test is the routine text there.
- For Y10 the two operators stand in one range and in two, and a formula has two such operands.

`check-qualify` compares generated cases of every kind with a model of the rule, and runs those that are accepted.

## Failures of several constituents

The constituents of a parallel clause are fibers of the main thread, and
[take turns](cabi/tasks.md#when-they-take-turns) at fixed places.

A failure ends the others before any of them runs again. So exactly one fails, the same one on every engine and at any
number of workers.

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| P1 | "Exactly one of these failure outcomes becomes the program failure": two constituents that can each fail, of one parallel clause and of two nested ones | `tests/run/fail_par_two_fail.a68`, `tests/run/fail_par_two_clauses.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| P2 | "`DPAR` selects by index (§5.11.2), and still does so inside a constituent, where its outcome becomes that constituent's failure": two units that fail at once on several workers | `tests/run/fail_par_dpar_index.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| P3 | "After a failure, constituents halted at `DOWN` are terminated like any others, even if only the failed constituent could have released them": the failure is the program's, never `deadlock` | `tests/run/fail_par_fail_halted.a68`, `tests/run/fail_await_in_par.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| P4 | "`deadlock` is then the program failure, a single failure outcome however many tasks are blocked" | `tests/run/par_l4.a68`, `tests/run/fail_par_nested.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| P5 | "The failure does not wait for a call of foreign code in which a sibling is: the program ends with that call in progress, and so does a program that jumps to `stop`" | `tests/run/fail_beside_call.a68`, `tests/run/stop_beside_call.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |

## Category 4 of the test categories

§10.4's category 4 requires "documented policy applied". No test carries a category. The harness compares every engine
with one golden, so these tests hold PA/68's documented policy wherever they run.

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| K1 | "transput event not mended, or a format that begins again with nothing changed (§3.8)": the row `F-event-not-mended` of `spec/manifest.md` 7, held by the tests of E6 to E10, E23 and E24 | `tests/transput/fail_format_restart.a68`, `tests/transput/fail_format_no_picture.a68`, `tests/transput/fail_not_mended_line.a68`, `tests/transput/fail_not_mended_lfe.a68`, `tests/transput/fail_pages_true.a68`, `tests/transput/fail_not_mended_format.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |
| K2 | "a program that waits while a durable callback exists (§4.3)": the row for `deadlock` of `spec/manifest.md` 7 | `tests/ffi/deadlock_durable_waits.a68`, `tests/ffi/callbacks_ticker.a68` | `check-testlists`, `check-ffi` | ref aot jit opt workers |
| K3 | "a yield that depends on how §9.1 takes an integral operand at a size where widening is not total": `spec/manifest.md` 6 and 7, against the exact model's values | `tests/run/mixed_forms.a68`, `tests/run/mixed_fp8_fp4.a68`, `tests/run/fail_beyond_fp8_x_plus_k.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped`, `check-testlists` | ref aot jit opt workers |

K2 passes where the program goes on when the callback is called. It fails where the program reports `deadlock`, or does
not end.

## Findings

Where PA/68 and the Foundation's text differ, and the tests pin what PA/68 does.

### Characters that cannot be converted

§3.8 counts a character that cannot be converted on output among the events that the Report tests again. In PA/68 the
event never arises: U1.

### One failure of several

Under PA/68's fibers exactly one constituent ever fails. Two failures at once arise only inside a `DPAR`, which selects
by index. The tests pin that outcome, although §10.4 lets them accept any of the possible ones.

A-49 speaks of several outcomes for one return. They do not arise: U3.

## How this is checked

`make check-testlists` holds the tables to the tree, and then runs what the lists ask for and no other target runs.

### What it holds of the tables

- Every row quotes words that the Foundation has, or section 10.2 of Companion F. When a list is revised, the check names
  the rows whose words are gone.
- Every part of the lists of both is quoted by some row.
- Every test is a file of the tree, and a target that the row names runs it.
- Every target is one of the whole check, and runs a test of the row.
- Every configuration is that of a command line that runs a test of the row.

### How it reads the Makefile

It reads the targets from the Makefile's recipes. A line that only compiles or dumps a test does not run it.

The tests of `check-sep` are named in the text here and not counted, because that tool is given a build and not an
engine.

### What it runs

| Tests | Where |
|---|---|
| the transput events, the widening operators, the parallel clauses | with four workers, with and without the optimiser |
| the parallel clauses | also with 128 workers, and on the interactive engine |
| the durable callbacks | on every engine; compiled with one, four and 128 workers, and with the optimiser with one and four |
| the callbacks that only Companion F's lists ask for | on every engine; compiled with one worker and four, with and without the optimiser |
| the forms at `LONG` and `LONG LONG` | on the interactive engine, with the optimiser, and on the interpreter that PA/68 built |

### What it cannot hold

- How many rows an item needs. Rows such as E1 to E10, E23 and I1 to I4 divide one item by event or by size, and a
  missing one is not told.
- Whether a test does what its row says.

Whoever changes this document reads those.
