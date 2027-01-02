# The tests of the callbacks

Which tests hold what `spec/foreign_interface.md`, the Foundation's companion F, asks for in its section 10.2. The headings
are those of its lists. The other lists, and how the tables are read, are in
[The Foundation's test lists](../testlists.md#how-to-read-the-tables).

A held outcome is shown by the C function itself: behind the callback it writes a line by a write of its own, and the
program's outcome comes after it.

## A routine given to a call

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B1 | "a routine that the function calls once and one that it calls many times, whose results the function uses" | `tests/ffi/callbacks.a68`, `tests/ffi/callbacks_more.a68` | `check-ffi` | ref aot jit opt workers |
| B2 | "parameters and results of every class of the platform's convention" | `tests/ffi/callbacks.a68`, `tests/ffi/callbacks_more.a68` | `check-ffi` | ref aot jit opt workers |

## What C and a routine give each other

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B3 | "a name that C gives, read and written by the routine" | `tests/ffi/callbacks.a68`, `tests/ffi/callbacks_more.a68` | `check-ffi` | ref aot jit opt workers |
| B4 | "such a name kept beyond the callback, which fails with `F-scope`, whether it names C's storage or storage the call was lent": also what is made from it; the program's own name of that storage stays | `tests/ffi/callbacks_scope.a68`, `tests/ffi/callbacks_name_kept.a68`, `tests/ffi/callbacks_name_rowed.a68`, `tests/ffi/callbacks_name_element.a68`, `tests/ffi/callbacks_name_field.a68`, `tests/ffi/sessions/names_made.in`, `tests/ffi/callbacks_name_own.a68` | `check-ffi` | ref aot jit opt |
| B5 | "two names of one storage, which are one name" | `tests/ffi/callbacks_alias.a68`, `tests/ffi/callbacks_names_one.a68` | `check-ffi` | ref aot jit opt |
| B60 | "the null pointer, which is the nil name, and an object's name, which is one with that C gives" | `tests/ffi/callbacks_names_one.a68` | `check-ffi` | ref aot jit opt |
| B61 | "a structure that a routine yields, whose padding C reads as zeros" | `tests/ffi/callbacks_more.a68` | `check-ffi` | ref aot jit opt |
| B62 | "a name that C gave, handed on to a C function: bytes behind it that are no value stay": a constant's too | `tests/ffi/callbacks_names_bytes.a68` | `check-ffi` | ref aot jit opt |
| B6 | "a truth value that C passes as another byte than 0 or 1, by itself and as a field of a structure" | `tests/ffi/callbacks_more.a68`, `tests/ffi/callbacks_truths.a68` | `check-ffi` | ref aot jit opt |

## A trampoline called in the wrong place

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B7 | "one that C calls after its call has returned, which ends the process with the diagnostic" | `tests/ffi/callbacks_kept.a68`, `tests/ffi/callbacks_quarantine.a68`, `tests/ffi/callbacks_left_kept.a68`, `tests/ffi/callbacks_left_kept_inside.a68`, `tests/ffi/sessions/callbacks_kept_after.in`, `tests/ffi/sessions/callbacks_stand_inputs.in` | `check-ffi` | ref aot jit opt |
| B95 | "the same where the task that made the call has not gone on yet, or has been left before it did": also where the callback was under way | `tests/ffi/callbacks_returned_jump.a68`, `tests/ffi/callbacks_returned_outcome.a68`, `tests/ffi/callbacks_returned_served.a68`, `tests/ffi/callbacks_returned_fin.a68`, `tests/ffi/callbacks_returned_inside.a68`, `tests/ffi/callbacks_returned_sibling.a68`, `tests/ffi/callbacks_returned_thread.a68`, `tests/ffi/callbacks_returned_goes_on.a68`, `tests/ffi/callbacks_returned_under_way.a68`, `tests/ffi/callbacks_out_home.a68`, `tests/ffi/callbacks_out_asked.a68`, `tests/ffi/callbacks_out_nested.a68`, `tests/ffi/sessions/callbacks_returned_left.in` | `check-ffi` | ref aot jit opt workers |
| B8 | "one that C calls from another constituent, from another task's call or on a worker, which ends the process with the same diagnostic" | `tests/ffi/callbacks_other_fiber.a68`, `tests/ffi/callbacks_other_task.a68`, `tests/ffi/callbacks_other_worker.a68` | `check-ffi` | ref aot jit opt workers |

## Durable trampolines

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B9 | "one that C calls during a later call" | `tests/ffi/callbacks_durable.a68` | `check-ffi` | ref aot jit opt workers |
| B10 | "one whose routine's environ has ended, which fails with `F-scope` at the call" | `tests/ffi/callbacks_durable_ended.a68` | `check-ffi` | ref aot jit opt |
| B11 | "one that C calls after its release, which ends the process with the diagnostic" | `tests/ffi/callbacks_durable_called.a68` | `check-ffi` | ref aot jit opt |
| B12 | "one released while a call of it is on its way, which runs the routine it called" | `tests/ffi/callbacks_on_its_way.a68`, `tests/ffi/callbacks_threads_release.a68`, `tests/ffi/callbacks_retire_queued.a68` | `check-ffi` | ref aot jit opt workers |
| B13 | "a release of a handle released already, of one made by no `callback` and of the trampoline of a call, each `F-implementation`" | `tests/ffi/callbacks_durable_twice.a68`, `tests/ffi/callbacks_durable_bogus.a68`, `tests/ffi/callbacks_durable_self.a68` | `check-ffi` | ref aot jit opt |
| B15 | "one that a task calls: with a pure routine, which runs, and with another, which fails with `F-implementation` at that call" | `tests/ffi/callbacks_durable.a68`, `tests/ffi/callbacks_durable_task.a68` | `check-ffi` | ref aot jit opt workers |

## What a durable trampoline keeps

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B14 | "a handle released already whose release, after more than 1024 other trampolines have ended, still names no other" | `tests/ffi/callbacks_stale_release.a68` | `check-ffi` | ref aot jit opt |
| B63 | "a call through such a handle, which ends the process with the diagnostic" | `tests/ffi/callbacks_stale_call.a68` | `check-ffi` | ref aot jit opt workers |
| B64 | "a routine whose environment only its trampoline holds, called after collections": natively, a collection behind every allocation | `tests/ffi/callbacks_durable.a68` | `check-ffi` | aot opt workers |
| B65 | "durable trampolines made without end, which end with `F-resource-exhaustion` where the system gives no more storage": the limit is set a little above what is in use; a million are had without one | `tests/ffi/fail_callbacks_no_room.a68`, `tests/ffi/callbacks_durable_many.a68` | `check-ffi` | aot jit opt workers |

## A call on its way at the release

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B66 | "a `DOWN` that this call ends, and a row that it writes while the program reads it" | `tests/ffi/callbacks_let_go.a68` | `check-ffi` | ref aot jit opt workers |
| B67 | "such a call as the last event that could raise a semaphore, behind which the deadlock is reported" | `tests/ffi/fail_let_go_deadlock.a68` | `check-ffi` | ref aot jit opt workers |

## Outcomes held until the foreign call returns

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B16 | "a jump, a failure and a stop out of a callback of the user task" | `tests/ffi/callbacks_pending.a68`, `tests/ffi/callbacks_failure.a68`, `tests/ffi/callbacks_stop.a68` | `check-ffi` | ref aot jit opt workers |
| B17 | "a failure out of a callback of a task of a deterministic body" | `tests/ffi/callbacks_failure_task.a68` | `check-ffi` | ref aot jit opt |
| B19 | "a jump to `fin` and a stop that revokes, whose postludes run behind the call's return" | `tests/ffi/callbacks_fin.a68`, `tests/ffi/callbacks_stop_revoke.a68` | `check-ffi` | ref aot jit opt |

## Outcomes of constituents

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B18 | "a jump, a failure and a stop of a constituent of a parallel clause inside the callback" | `tests/ffi/callbacks_par.a68`, `tests/ffi/callbacks_par_fail.a68`, `tests/ffi/callbacks_par_stop.a68` | `check-ffi` | ref aot jit opt |
| B68 | "a jump and a failure out of a callback of a constituent's own call, which wait for the return of that call" | `tests/ffi/callbacks_threads_held.a68` | `check-ffi` | ref aot jit workers |
| B69 | "a constituent that was halted inside a callback, whose jump behind the return of the call is an ordinary one" | `tests/ffi/callbacks_stale_fiber.a68` | `check-ffi` | aot jit opt |

## What else meets a held outcome

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B20 | "a stop that writes the books, which are written behind the call's return": C sees the book's file empty behind the callback | `tests/ffi/callbacks_stop_book.a68` | `check-testlists` | ref aot jit opt workers |
| B21 | "the callbacks that C calls while the outcome waits, which run no PA/68 code" | `tests/ffi/callbacks_pending.a68`, `tests/ffi/callbacks_pending_each.a68` | `check-testlists`, `check-ffi` | ref aot jit opt workers |
| B70 | "a durable trampoline that the function calls meanwhile, which yields its pending value" | `tests/ffi/callbacks_pending_durable.a68` | `check-ffi` | ref aot jit opt workers |
| B71 | "a jump to a label of a clause that another constituent elaborates, which fails with `F-scope`" | `tests/ffi/fail_par_jump_callback.a68` | `check-ffi` | aot jit opt |
| B22 | "a jump that leads through two foreign calls and waits at each" | `tests/ffi/callbacks_two_calls.a68` | `check-testlists` | ref aot jit opt workers |
| B23 | "two constituents that would both leave the callback: the outcome is the first one's, and nothing of the other's shows": a jump before a failure, and two jumps | `tests/ffi/callbacks_first_outcome.a68` | `check-testlists` | ref aot jit opt workers |

## Calls of other constituents

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B72 | "a failure and a stop, which end the program with the function in its call" | `tests/run/fail_beside_call.a68`, `tests/run/stop_beside_call.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |
| B73 | "a jump, which is done when the function has returned" | `tests/run/foreign_blocking_left.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |

## The pending value

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B24 | "zeros where the hole has no pending part, for a routine that yields a scalar and for one that yields a structure" | `tests/ffi/callbacks_pending.a68`, `tests/ffi/callbacks_pending_each.a68` | `check-testlists`, `check-ffi` | ref aot jit opt workers |
| B25 | "the value of a pending part, for one routine parameter and for each of several" | `tests/ffi/callbacks_pending.a68`, `tests/ffi/callbacks_pending_each.a68` | `check-testlists`, `check-ffi` | ref aot jit opt workers |
| B26 | "the value of the pending part of `callback`, while an outcome of a durable trampoline's routine is held" | `tests/ffi/callbacks_durable.a68` | `check-ffi` | ref aot jit opt workers |
| B27 | "a formula, a closed clause and a choice clause as the unit of a pending part" | `tests/ffi/callbacks_pending_units.a68` | `check-ffi` | ref aot jit opt |
| B28 | "every pending part that does not fit, rejected with `E-FFI-16`" | `tests/run/fail_callback_modes.a68`, `tests/run/fail_callback_durable.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |

## Threads of foreign code

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B29 | "a callback that a thread the runtime does not know calls, served at a poll of the program and where the program waits" | `tests/ffi/callbacks_threads.a68`, `tests/ffi/callbacks_ticker.a68`, `tests/ffi/callbacks_read_wait.a68` | `check-ffi` | ref aot jit opt workers |
| B30 | "a failure in such a callback, which is a program failure" | `tests/ffi/callbacks_served_fail.a68` | `check-ffi` | ref aot jit workers |
| B31 | "a jump out of such a callback, which fails with `F-scope`" | `tests/ffi/callbacks_served_jump.a68` | `check-ffi` | ref aot jit workers |
| B32 | "such a callback that halts at a `DOWN`, and one whose own call is marked `BLOCKING`, which go on at the next poll or wait" | `tests/ffi/callbacks_served_down.a68`, `tests/ffi/callbacks_served_blocking.a68`, `tests/ffi/callbacks_served_turns.a68` | `check-ffi` | ref aot jit opt workers |
| B33 | "a trampoline of a call that has returned while the request waited, which ends the process with the diagnostic" | `tests/ffi/callbacks_on_its_way_call.a68` | `check-ffi` | ref aot jit opt workers |

## A stop and a jump to `fin` on such a thread

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B74 | "a stop in such a callback, one that revokes and one that writes the books, and a jump to `fin`: each ends the program" | `tests/ffi/callbacks_stop_served.a68`, `tests/ffi/callbacks_stop_served_call.a68`, `tests/ffi/callbacks_stop_served_revoke.a68`, `tests/ffi/callbacks_stop_served_book.a68`, `tests/ffi/callbacks_fin_served.a68` | `check-ffi` | ref aot jit opt workers |
| B80 | "callbacks under way when one jumps to `fin`, and what their threads ask for later: each yields its pending value, and a postlude waits for the threads" | `tests/ffi/callbacks_leave_fin.a68`, `tests/ffi/callbacks_fin_inner.a68`, `tests/ffi/callbacks_fin_clause.a68`, `tests/ffi/callbacks_fin_later.a68`, `tests/ffi/callbacks_fin_waits.a68`, `tests/ffi/callbacks_fin_file.a68` | `check-ffi` | ref aot jit opt workers |

## What C calls behind a jump to `fin`

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B84 | "functions of the program, of a constituent and of a callback that are out at the jump, and that a postlude waits for: what they call in the program's text yields its pending value" | `tests/ffi/callbacks_fin_calls.a68`, `tests/ffi/callbacks_fin_user_call.a68`, `tests/ffi/callbacks_fin_callback_call.a68` | `check-ffi` | ref aot jit opt workers |
| B85 | "a durable routine of a module that is not revoked yet, which runs, whoever calls it, and which halts, fails or jumps to `fin`" | `tests/ffi/callbacks_fin_module.a68`, `tests/ffi/callbacks_fin_module_halts.a68`, `tests/ffi/callbacks_fin_module_again.a68`, `tests/ffi/callbacks_fin_second.a68`, `tests/ffi/fail_fin_deadlock.a68`, `tests/ffi/callbacks_fin_asked.a68`, `tests/ffi/callbacks_fin_polls.a68`, `tests/ffi/callbacks_fin_polls_clause.a68`, `tests/ffi/callbacks_fin_inside.a68`, `tests/ffi/fail_fin_module.a68` | `check-ffi` | ref aot jit opt workers |
| B94 | "such a routine, called by a function at which an outcome waited, or that an ordinary jump had left, which runs too, and whose jump out of itself fails with `F-scope`" | `tests/ffi/callbacks_fin_held.a68`, `tests/ffi/fail_fin_jump.a68`, `tests/ffi/fail_fin_jump_clause.a68` | `check-ffi` | ref aot jit opt workers |
| B86 | "a name that C gave a callback that the jump leaves: what was written is there, and nobody writes there later" | `tests/ffi/callbacks_fin_names.a68`, `tests/ffi/callbacks_fin_names_gone.a68` | `check-ffi` | ref aot jit opt workers |

## What such a routine needs

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B91 | "one that needs a variable of the program around its module, or of the module that holds its own, which runs; one over a range of a routine that the program had called, which yields its pending value" | `tests/ffi/callbacks_fin_around.a68`, `tests/ffi/callbacks_fin_recursion.a68`, `tests/ffi/callbacks_fin_once.a68` | `check-ffi` | ref aot jit opt workers |
| B92 | "one over a range that had ended before the jump, which fails with `F-scope`" | `tests/ffi/fail_fin_around.a68` | `check-ffi` | ref aot jit opt workers |
| B89 | "one of a module that has been revoked, and one of the program that needs a variable of the module alone: each yields its pending value" | `tests/ffi/callbacks_fin_module.a68`, `tests/ffi/callbacks_fin_packet.a68`, `tests/ffi/callbacks_fin_structure.a68`, `tests/ffi/fail_fin_durable.a68` | `check-ffi` | ref aot jit opt workers |

## Such callbacks beside parallel clauses

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B55 | "a constituent that computes until such a callback has come, and a parallel clause in the callback, one constituent of which is in a call marked `BLOCKING`" | `tests/ffi/callbacks_trees.a68`, `tests/ffi/callbacks_trees_down.a68` | `check-ffi` | ref aot jit opt workers |
| B56 | "a jump that leaves a constituent whose function waits for such a thread, which is done when the function has returned" | `tests/ffi/callbacks_leave.a68`, `tests/ffi/callbacks_leave_join.a68`, `tests/ffi/callbacks_stand_left.a68` | `check-ffi` | ref aot jit opt workers |
| B57 | "a callback of the call that a jump leaves, halted at a `DOWN`: its thread gets the pending value" | `tests/ffi/callbacks_leave_halted.a68` | `check-ffi` | aot jit opt workers |
| B58 | "threads that call without a pause, between which the program has its turn" | `tests/ffi/callbacks_many_callers.a68` | `check-ffi` | ref aot jit opt workers |

## Such a callback over an environ that has ended

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B59 | "one that is halted while a routine returns, a jump is made or a block ends that its environ belongs to, which fails with `F-scope` where it would go on" | `tests/ffi/callbacks_environ_return.a68`, `tests/ffi/callbacks_environ_jump.a68`, `tests/ffi/callbacks_environ_block.a68`, `tests/ffi/callbacks_environ_call.a68`, `tests/ffi/callbacks_stand_place.a68`, `tests/ffi/callbacks_stand_place_released.a68` | `check-ffi` | aot jit opt workers |
| B83 | "one that waits for its units, for a jump of its own or behind a failure when that environ ends": the failure is the one that is told | `tests/ffi/callbacks_stand_loop.a68`, `tests/ffi/callbacks_stand_leaves.a68`, `tests/ffi/callbacks_stand_outcome.a68` | `check-ffi` | aot jit opt workers |
| B79 | "a routine that such a one gives to a call, a constituent of a clause in it and a label in its text, when that environ has ended: none runs, and the next block's row stays as it is" | `tests/ffi/callbacks_stand_home.a68`, `tests/ffi/callbacks_stand_thread.a68`, `tests/ffi/callbacks_stand_chain.a68`, `tests/ffi/callbacks_stand_inside.a68`, `tests/ffi/callbacks_stand_clause_home.a68`, `tests/ffi/callbacks_stand_clause_thread.a68`, `tests/ffi/callbacks_stand_late.a68`, `tests/ffi/callbacks_stand_label.a68` | `check-ffi` | aot jit opt workers |

## Threads of calls marked `BLOCKING`, and output

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B34 | "a callback on the helper thread of a constituent's call marked `BLOCKING`, which runs in that constituent" | `tests/ffi/callbacks_threads_par.a68`, `tests/ffi/callbacks_threads_held.a68` | `check-ffi` | ref aot jit opt workers |
| B81 | "a stop in a callback on that thread, behind which nothing of the program runs" | `tests/ffi/callbacks_stop_blocking.a68`, `tests/ffi/sessions/callbacks_stop_blocking.in` | `check-ffi` | ref aot jit opt workers |
| B35 | "what a callback has written, which is written out before its thread goes on" | `tests/ffi/callbacks_order_out.a68`, `tests/ffi/callbacks_order_file.a68` | `check-ffi` | ref aot jit opt workers |

## Cancellation

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B36 | "a task cancelled while its routine runs inside the function, which comes to the routine's end and is cancelled at the call's return" | `tests/ffi/callbacks_cancel.a68` | `check-ffi` | aot opt workers |
| B37 | "the tasks that such a routine creates meanwhile, which come to their ends" | `tests/ffi/callbacks_cancel_values.a68` | `check-ffi` | aot opt workers |
| B38 | "a group begun inside a callback, one unit of which fails, which its own outcome cancels": on the task of a future | `tests/ffi/callbacks_group_fails.a68` | `check-testlists` | ref aot jit opt workers |

## Sessions

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B39 | "an input that fails while threads of foreign code call back, which answers them with the pending value" | `tests/ffi/sessions/callbacks_fail_served.in`, `tests/ffi/sessions/callbacks_fail_blocking.in` | `check-ffi` | jit |
| B40 | "a request that comes between two inputs, which a later input's poll or wait serves" | `tests/ffi/sessions/callbacks_between.in` | `check-ffi` | jit |
| B75 | "an input that stops in a callback, of its own call and of a thread of foreign code: the input ends there, the thread gets the pending value, and the next input runs" | `tests/ffi/sessions/callbacks_stop_inputs.in` | `check-ffi` | jit |
| B41 | "an input that fails while a constituent is halted inside a callback, whose function returns before the failure is told" | `tests/ffi/sessions/callbacks_left_inside.in` | `check-ffi` | jit |
| B82 | "a constituent of a clause in a callback that fails or stops, which ends the input, and the session goes on" | `tests/ffi/sessions/callbacks_clause_fails.in`, `tests/ffi/sessions/callbacks_stop_blocking.in` | `check-ffi` | jit |

## Callbacks over the end of an input

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B88 | "a durable callback over a local of one that is halted, called in a later input and gone on with in another" | `tests/ffi/sessions/callbacks_watch_inputs.in` | `check-ffi` | jit |
| B87 | "a callback whose function returns between two inputs, and that fails, stops, would go on over an environ that has ended, or comes to the end of its stack there: the session goes on" | `tests/ffi/sessions/callbacks_outcome_between.in` | `check-ffi` | jit |
| B90 | "one that fails there while others are under way, which are left" | `tests/ffi/sessions/callbacks_outcome_others.in` | `check-ffi` | jit |
| B93 | "a routine of an input, one of a module that waits and one of a module that has been revoked, called by a postlude at the end of the session" | `tests/ffi/sessions/callbacks_fin_session.in`, `tests/ffi/sessions/callbacks_fin_session_revoked.in`, `tests/ffi/sessions/callbacks_fin_session_fin.in` | `check-ffi` | jit |

## Declarations

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B42 | "`callback` and `release callback` declared for several signatures and used" | `tests/ffi/callbacks_durable.a68`, `tests/ffi/sessions/durable_signatures.in` | `check-ffi` | ref aot jit opt workers |
| B43 | "each of the two in another shape, an operation declaration among them, rejected with `E-FFI-15`" | `tests/run/fail_callback_durable.a68`, `tests/run/fail_callback_operator.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |
| B76 | "each of the two under `--gnu`, rejected with `E-SYN-26`" | `tests/run/fail_callback_gnu.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |
| B77 | "each of the two inside a pure routine text, rejected with `E-EFF-4`" | `tests/run/fail_callback_durable.a68`, `tests/run/fail_callback_pure.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |
| B44 | "another intrinsic in a program, rejected with `E-FFI-8`" | `tests/run/fail_callback_durable.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |

## Routines that C cannot call

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| B45 | "a routine that takes a row and one that yields a name, given to a C function, rejected with `E-FFI-2`" | `tests/run/fail_callback_modes.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |
| B78 | "a routine that takes a routine, one that yields a routine and one that yields a row, given to a C function, rejected with `E-FFI-2`" | `tests/run/fail_callback_kinds.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |
| B46 | "a parameter of a hole marked `PURE` whose mode is `PROC`, not `PURE PROC`, rejected with `E-FFI-14`" | `tests/run/fail_callback_modes.a68` | `check-shipped`, `check-jit`, `check-run`, `check-c`, `check-native-run`, `check-opt` | ref aot jit opt |
