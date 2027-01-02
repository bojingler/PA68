# Failures

How a failure is told, how it leaves a routine and a task, and what the end of a stack is.

## How a failure is raised

`pa_fail (class, node, message)` makes the text and raises it through `pa_x_raise_text`:

```text
unit:line:column: error F-class: message in task path
```

| Where | What happens |
|---|---|
| in the program's own task | the standard output is written out, then the text; the program ends with the status of the class |
| in an input of a session | the same text; the input ends and the session goes on |
| in another task | the outcome (`pa_failure`: status and text) is kept in the task's record, and the task is unwound to where the worker began it |
| inside a callback | it waits until the C function has returned: [What cannot pass through C](callbacks.md#what-cannot-pass-through-c) |

The statuses are in [the options](../options.md#the-status-a-tool-ends-with). The position comes from a table of the
nodes, sorted, that the backend writes (`pa_pos`).

### Notes

An `AWAIT` that a failure passes adds a note with its position. The same `AWAIT` again and again, as in a recursion
through futures, is one note with a count: `(N times)`.

## The path of a task

It names where a task was made, and is the same whichever worker runs it: `main/DPAR@pos[i]/DPAR FOR@pos[k]/ASYNC@pos`.

| Task | Its name |
|---|---|
| a unit of a `DPAR` | the position of the unit |
| an iteration of a `DPAR FOR` | the position of the loop and the number of the iteration |
| a future | the position of the `ASYNC`, below its creator's path |

A path longer than 2000 characters is written as its first 2000 and `...`, on every engine.

### How a worker keeps it

As text (`pa_task_path`). `run_task` saves and restores it around a task that it runs in place, because an awaited
future has a path of its own.

A chunk of a loop does not write its index. It records where the index belongs and which one it is at, and
`pa_task_path_sync` completes the text when somebody reads it.

## The end of a stack

A machine stack that runs out is `F-resource-exhaustion`. The program's own ends the program, with status 71:

```text
pa68: error F-resource-exhaustion: the stack is exhausted in task main
```

[Stacks](../native/stacks.md) has how stacks are made and probed. How a program asks for larger ones is in
[the pragmats](../options/pragmats.md#stacks).

### Whose end it is

A handler of the signal decides (`stack_fault` in `rt/c/pa68par.c`). Every thread that runs compiled code has an
alternate stack for it.

A fault counts only in the guard of the stack that is in use, which is the one the stack pointer lies in:

| Stack | Where its end comes from |
|---|---|
| the main thread's | the system, when the program starts |
| the program's own, where it [asks for one](../native/stacks.md#a-main-stack) | its own guard |
| a worker's | the system, when the worker starts |
| the fiber of a parallel constituent, also where a helper runs it | its own guard |

The guard of the main thread is the gap that the kernel keeps on either side of that end. Where its stack has no limit,
a fault near the stack pointer counts.

Any other fault may be [a C function's](#a-fault-inside-a-c-function).

### In a task

It is the task's failure wherever the task can be unwound safely (`may_unwind`):

- the instruction lies in the program's compiled code;
- the thread does not hold the pool's lock;
- it is not inside a callback, because frames of a C function lie between;
- the task has begun no group that it has not joined, because the group's units write into its frames;
- there is an entry to go to: the task's, or that of a session's input.

It is then selected, awaited or dropped as any failure is. A session goes on after the failed input.

#### Before the jump

The handler gives back the park of a call that may wait, and unblocks the signal. The landing gives the dead part of the
stack back to the system.

### Otherwise

The whole program ends (`pa68_sys_exit_now`):

- What the descriptors hold is written out, behind what another thread is writing. Not where the thread itself was inside
  an output call.
- Nothing else of an orderly end is done and nothing is allocated, because the thread may hold any lock.
- The line names a path only for the program's own task and a constituent of a parallel clause.

For a constituent it reads `the stack of a parallel constituent is exhausted`.

In an input of a session the failure of a constituent or a callback is raised on its own stack, from the top. On the
user task's stack a C function may be out.

### The runtime's room

The last part of every stack is the runtime's (`STACK_ROOM`). A poll, an `AWAIT`, the beginning of a group or of a
parallel loop that finds less left is the end of that stack.

It is the task's failure where the task can be unwound, else the program's end.

So a collection, or a task that is run in place, never meets the end by itself, and no task begins without the room for
its landing.

### Frames larger than a guard

No frame steps over a guard: [natively](../native/stacks.md#a-frame-larger-than-the-margin) a large one is taken page by
page. For the C path and the runtime the C compiler does it (`-fstack-clash-protection`).

## A fault inside a C function

The same handler takes the signals of a fault (`foreign_fault` in `rt/c/pa68par.c`; `SIGBUS`, `SIGILL`, `SIGFPE` and
`SIGABRT` besides). Where a C function runs that the program has called, it writes the line `E-RT-2`.

### The word of the call

A thread has a word for it, `pa_c_call` (`rt/c/pa68rt.h`). The emitted text stores the call's node there before every
call of a C function, and 0 behind it: an instruction each.

The handler reads this word. It asks nothing of the stack, which the function may have written over or left for one of
its own.

So the word names the call in progress. A signal handler of a library that interrupts the function and fails is told as
that call too.

### Where the word changes

- A callback sets the word aside and puts it back at its return (`pa_x_cb_enter`, `pa_x_cb_leave`). While the routine
  runs, no C function does.
- A jump or a failure that leaves a callback leaves 0, which is right where it arrives.
- A constituent's call marked `BLOCKING` stores the word of the thread that makes it.
- C's `longjmp` over a callback restores nothing. The word stays 0, or names the call that has jumped.

### The functions' names

Every call has an entry in the section `pa68_calls`: its node, and the distance to the function's name. An object
registers its entries when it is loaded (`pa_x_call_names`), as it registers its code. The handler alone reads them.

A name that the runtime exports (`rt/c/pa68ffinames.h`) is no foreign function: a tool that PA/68 has compiled calls
some of them.

### Where the word is 0

- In a thread that the runtime does not know: a C library has begun it, and the line says so.
- In a thread of the runtime's: the program's own code or the runtime is at fault. The system ends the program without a
  line.

### The end

One thread makes it (`pa_x_fault_end` in `rt/c/pa68ffi.c`): the lines that the program holds, then the message. Another
that fails meanwhile gives it the time and writes nothing.

Then the signal is sent again with its default effect. So the system sees the process end by the fault, with the place
of the instruction.

Nothing here allocates or needs much of the signal's stack, which may be a small one of a library's. The wait for the
lock of the lines has an end. `SIGPIPE` is held back while the handler writes.

### A handler of a library's

`SIGSEGV` is the runtime's, for the ends of the stacks. A handler that a library has set for it before is called as the
system would call it (`library_handler`):

- with the signals held back that it asked for;
- once, where it asked for that.

But it runs on the runtime's signal stack.

For the other signals the library's own handler stays in its place.

### In the interpreter

It names the call to the generic caller before it makes it (`tell_call` in `src/engine/interp.a68`). While the function
runs, its thread knows the place (`ffi_at` in `rt/c/pa68ffi.c`), as a compiled program's does by the word.

From the first call of a C function on, the caller also has the text that the interpreter holds (`held_told`,
`held_goes`). A write hands over what it adds, and what goes to the host is taken away first.

So a function may fail at any moment, on any thread.

## Storage that the system refuses

The system layer reports it through its allocator (`Checked` in `rt/sys/src/lib.rs`), also for the tables of the
collector. It is the same failure, `F-resource-exhaustion`.

## A jump to a frame that is not there

A jump is judged before it is made (`pa_x_jump_at`). It is `F-scope` where

- a constituent jumps to a frame that no fiber around it owns, for instance of a sibling;
- a postlude jumps to a frame older than [the revocation](../transput/inside.md#the-revocation) that runs it.

## How this is checked

- `tests/run/fail_*` hold the texts and statuses, on every engine.
- `tests/tools/stackend-check.py`, with `tests/stackend` and `tests/limits`: ends of stacks.
- `tests/native/exhaust_test.c`: storage that the system refuses.
- `tests/tools/faults-check.py`, with `tests/ffi/faults`: faults in C functions from every place a call can stand in,
  and the stores around the calls in the objects.
