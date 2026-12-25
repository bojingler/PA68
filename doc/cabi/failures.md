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
a fault near the stack pointer counts. Any other fault is left to the system.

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

### The runtime's room

The last part of every stack is the runtime's (`STACK_ROOM`). A poll, an `AWAIT`, the beginning of a group or of a
parallel loop that finds less left is the end of that stack.

It is the task's failure where the task can be unwound, else the program's end.

So a collection, or a task that is run in place, never meets the end by itself, and no task begins without the room for
its landing.

### Frames larger than a guard

No frame steps over a guard: [natively](../native/stacks.md#a-frame-larger-than-the-margin) a large one is taken page by
page. For the C path and the runtime the C compiler does it (`-fstack-clash-protection`).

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
