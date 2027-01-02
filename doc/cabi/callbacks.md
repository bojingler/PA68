# Callbacks

How C calls a routine of the program. What a program may do with it is in `spec/foreign_interface.md`, section 4.4.

## The two kinds

| Kind | Made by | Lives |
|---|---|---|
| for a call | a routine as an actual parameter of a C function | until that call returns |
| durable | the intrinsic `callback`, which the program declares | until `release callback` |

Both are a *trampoline*: a C function pointer that leads to a record, and so to the routine.

## For a call

The instruction `callback` stands before the call. It has the routine, and the pending value of the hole.

### The record

`pa_x_cb_for_call` takes a record of the thread (`pa_cb_record`) and a stub. The record has the routine, the adapter and
the pending value. The records of trampolines that live are roots of the collector.

### The stub

It is a few bytes of code that load the address of its slot and jump through it. The slots, which name record and entry,
lie in the page behind.

A page of stubs is written while it cannot be executed, and never again.

### Behind the call

`pa_x_cb_end` ends every stub of the call. A later call of one ends the process with status 70 and a diagnostic. An
ended stub is used again only after many others of its thread have ended.

Where an outcome waits (`pa_cb_pend`), the text goes to `pa_x_cb_resume`. In a call marked `BLOCKING` it does so behind
`blocking end`.

## The adapter

Every signature has one: natively `pa_cbaN` beside the task thunks, through C a function of the same name before the
routines, which is reached through `pa_cb_bridge`. It

1. keeps every register that belongs to the C caller;
2. takes the arguments as C gives them: a name as a pointer, a truth value made 0 or 1, also inside a structure;
3. opens a boundary (`pa_x_cb_enter`);
4. calls the routine;
5. gives the result back by its class, with zeros in the bytes that are no value.

### The boundary

It notes the tops of the data stack and of the chain of frames, the innermost group, the task and the fiber. It has a
fresh age for the names that C gives.

A trampoline for a call names the task, fiber and worker that made it. Where another task, fiber or worker of the
program calls it, the process ends with status 70.

A thread that the runtime does not know is another matter: [Calls from other threads](#calls-from-other-threads).

### What cannot pass through C

A jump out of the callback, a failure and a stop land at the innermost boundary (`cb_land`), where the state is again
the boundary's.

- The outcome waits, and the adapter gives C the pending value.
- Every callback that is entered meanwhile gives its pending value at once.
- When the C function has returned, the outcome goes on.

So the first outcome is the one that counts: while one waits, no PA/68 code runs in that thread.

Natively the landing sets the stack and frame pointers that the adapter wrote. Through C it is `__builtin_longjmp`.

### Polls

A poll inside a callback is no cancellation point of its task.

### Inside a call marked `BLOCKING`

The main thread counts as waiting while it is inside such a call, so that a collection does not wait for it.

A callback runs PA/68 code. So the boundary puts the thread among the active ones again, and it is waiting once more
when the callback has returned.

## Durable trampolines

`callback` makes a record of the same kind (`pa_x_cb_durable`) that also keeps

- a witness of the routine's environ, as [an event routine](../transput/inside.md#witnesses) has;
- whether the routine is pure.

Every call through it asks both. Where the environ has ended, or an impure routine is called on a task, the adapter
fails where the boundary is open: `F-scope` or `F-implementation`, held as every failure in a callback.

### What a callback stands on

While a callback is halted, waits at a join or is out in a function, the routine that it was made in may return, or a
block of it end.

So one question is asked wherever text of a callback begins or goes on: does what it stands on still live
(`stands_on_ended`)?

- The routine of a durable trampoline has a witness of its environ.
- A routine given to a call stands on what the text stands on that made the call. It keeps no witness, which every call
  would pay for.
- A constituent stands on what its clause stands on.

### Where that is asked

- A suspended fiber runs again (`resumed`), or a constituent begins.
- A jump lands.
- A callback begins for which the fiber has come home, or that another thread asks for.
- A callback ends in place (`pa_x_cb_leave`): it is asked for the text around it, for others may have run meanwhile.

Text whose environ has ended fails with `F-scope`. A callback that would begin yields its pending value.

Where the call has returned that a trampoline was made for, it is the diagnostic of an ended trampoline. That holds from
the function's return on, also while the fiber that made the call has not run again (`has_returned`).

### `release callback`

The handle must be a stub of the runtime whose record is durable and its own.

### After the end

- An ended record keeps its routine for a while, until many others of its thread have ended after it. So a call that had
  read the record just before still runs the right routine.
- A released one still has its environ asked.
- Its stub is never used again, because its address is all that a `FOREIGN` value holds. So a program that makes
  trampolines without end takes ever more pages. Where the system refuses one, it is `F-resource-exhaustion`, status 71.

## Calls from other threads

A thread that the runtime does not know, one that a C library started, may call

- a durable trampoline;
- a trampoline for a call, while that call is out.

The adapter then hands the main thread a request (`pa_x_cb_request`) and waits.

So a C function that waits for such threads is to be marked `BLOCKING`. Otherwise the main thread is inside it and
answers nobody, and the program waits for ever.

The work of a request is the adapter's inner part, `pa_cbiN`: the same call, with the adapter's frame.

### When the main thread answers

- at the polls, joins and awaits of the program's own task and of the constituents of a parallel clause;
- while it has nothing to run: a call marked `BLOCKING` is out, the program is halted at a `DOWN`, or every constituent
  is halted.

It does not answer while it runs a task for a join or an `AWAIT`, nor between two inputs of a session.

#### In the standard environment

Nor does it at the polls in the text of the standard environment and of the runtime core (`pa_x_collect_own`,
`pa_x_cancel_poll_own`). The table of files and the books are between two states at many of them.

So `print` is one action for a callback, except where it calls a routine of the program's or waits.

### How it is told

A request raises `pa_gc_pending` where the main thread can serve it. A poll that cannot lets the flag down, and it is
raised again where the main thread can.

### How it is run

As a fiber of no clause, under the path `callback`. A jump out of it is `F-scope`, but for one to `fin`. Its failure is
the program's.

- What it wrote is written out before the thread is answered.
- If it was halted and can go on, the next poll looks at it.
- A request that waits holds its record, so the record is not used again meanwhile.

### Trees

The user task with its constituents, at any depth, is a *tree*. So is every served callback with its constituents. Every
fiber names the top of its tree.

A poll, a join or an await takes up a fiber of another tree, and only of a callback's.

The tree that is left there is *interrupted* at the running fiber. None of its other fibers runs before that one.

For that fiber may stand at a join, its units writing into its frame. A sibling that ran might jump out of the clause.

One routine, `may_run`, says for every place whether a fiber may run.

### Whose turn it is

Behind the end of a callback the program goes on, where any of its fibers can. A poll takes up the callback that has
waited longest.

So threads that call without a pause keep neither the program nor another callback from its turn.

While a durable trampoline lives, a halted program is [no deadlock](tasks.md#when-none-can-run): another thread may
still call.

### When its trampoline is released meanwhile

The call holds the trampoline until it is over (`cb_calls`), and no
[row is lent](../ir/captures.md#when-somebody-may-write-meanwhile) so long. Until it is served, a halted program is no
deadlock.

A thread that has read the stub and not yet its record cannot be seen. So once a durable trampoline has been made
(`cb_durable_made`), a helper makes the user task's calls marked `BLOCKING` for good.

### Answered without running

A request gets the pending value, and its routine does not run or runs no further,

- in an input of a session that failed or stopped, and until the calls of the input are back;
- where a jump to `fin` has left the callback, the one that jumps among them;
- behind such a jump, where the routine [stands in the program's text](#behind-a-jump-to-fin);
- where the call that its trampoline was made for has been left, or an outcome waits for that call's return (`call_left`).

It is answered when nothing in its tree has [still to come out](tasks.md#what-is-left-and-has-to-come-out), because what C
gave the callback may be lent on.

## Callbacks and parallel clauses

Which thread makes a call marked `BLOCKING` is in [Tasks](tasks.md#a-c-function-that-waits).

- A callback on a helper brings its fiber home to the main thread. When the callback returns, the fiber goes back to the
  same helper.
- An outcome that waits belongs to its fiber, and is kept with its context.

### A constituent that is left inside a callback

When a sibling jumps out of the clause, such a constituent [comes out](tasks.md#what-is-left-and-has-to-come-out). It runs
again where it was suspended, lands at its boundaries one by one, and ends behind its C functions' returns.

The one that jumps waits for this.

## Behind a jump to fin

`text_lives` decides for every callback that begins: on the main thread in `cb_enter_here`, for a thread in
`cb_take_requests` and where its fiber begins.

### The tables of the texts

Each object tells whose text its routines stand in, three words a routine (`callback_texts` of `src/ir/ir.a68`).

The tables are the section `pa_cb_texts`. The linker puts it together, and the runtime reads it only when it asks: a
start pays nothing for it. In a session each text registers its own where it is loaded (`pa_x_cb_texts`).

| The routine stands in | The word beside its code |
|---|---|
| a module with a postlude | the postlude's code |
| a module without a postlude | 1 |
| the standard environment | 0 |
| the program | no entry |

A third word is 1 where the routine stands over its module's frame or what is around the module, and 0 where it stands
over a range of a routine in it.

A program that makes no trampoline at all has no such table. An object that is compiled apart has one if it has such
routines: another may make a trampoline of them.

### Whether its environ lives

A jump to `fin` gives no frame back. So an environ around a module is there as long as the module waits, and it is not
newer than the module (`around_waits`).

For a durable routine the witness is asked as well: a range may have ended before the jump.

### A function that was left calls one that runs

Its fiber runs no text. So the routine runs as for a thread, on a fiber of its own (`ask_here`), and may halt or fail
there. The fiber of the function waits for it and goes back.

## Between two inputs of a session

The user task is the session's own then, out on a helper while the next input is read and built. An outcome leaves every
other fiber, and not that one (`input_left`).

There is no input's entry to jump to: the fiber ends, and the session goes on where it was (`between_over`).

The frames that are watched on a fiber's stack outlive an input, as the fiber does (`pa_x_watch_reset`).

## In the interpreter

It makes a record in `rt/c/pa68ffi.c` with the classes, sizes and alignments of the parameters, and a stub that saves
every argument register. The parameters are then laid out in a block and handed to `callback_in` of
`src/engine/interp.a68`.

- The routine runs as a nested run of the task that made the call.
- What the calls lend to be written is exchanged with C where a callback begins and where it ends.
- A name that C gives is a cell of C's storage, of the callback's environ, exchanged in the same way.
- Where a jump to `fin` leaves a callback, the exchange is made before its thread is answered, and its names are given up
  (`leave_served`).

### Its table

The table of trampolines is the process's. A durable one outlives the input of a session that made it, so its entry says
in which run's modes its routine is described ([modes of an earlier input](../repl/inside.md)).

Whether the environ of a durable one's routine still lives is asked in the task that made it.

### Its requests

It has a queue of its own. A callback of another thread runs as a fresh task. One from the thread of a call that is out
runs as a nested run of the calling task.

Requests wait for a run's polls and waits, those of its constituents too. The start of a run answers none.

A call marked `BLOCKING` that the program itself makes goes to another thread here too, as in a compiled program.

## How this is checked

- `make check-ffi`: the programs `callback*` of `tests/ffi`, with C libraries that keep, repeat and nest calls.
- `tests/tools/cbcost-check.py`: what a callback costs.
- `tests/ffi/callbacks_threads_end.a68`: threads that call back and end.
