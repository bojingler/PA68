# Stacks

Where the stacks of a program lie, how they grow, and what happens where one ends. What their end means for
a program is in [Failures](../cabi/failures.md#the-end-of-a-stack).

## The stacks a program asks for

### The pragmats

`PR main stack SIZE PR` and `PR task stack SIZE PR` say what the code of a packet needs at least. The compiler takes the
largest over every unit, and writes them into the program as `pa_main_stack_kib` and `pa_task_stack_kib`.

A module compiled apart carries its request in its interface, so that counts too.

`PA68_MAIN_STACK` and `PA68_TASK_STACK` come before both.

### A task stack

It is the size of the workers' stacks and of a parallel constituent's, with the guard outside it.

### A main stack

It is a mapping of its own, with a guard below, on which `pa_x_user_task` runs the program in the main thread.

Without a request the program runs on the stack that the system gave.

### Why the program does not execute itself again

The tools do so with a higher limit. For programs it was not taken: a hard limit cannot be passed, every start would
cost twice, children would inherit the limit, and a session cannot do it.

### Limits of the requests

- The reference interpreter turns a request into a depth of calls. For the constituent of a parallel clause it counts
  along the whole chain of calls.
- Its thread for a blocking C call has a fixed stack (`STARTED_STACK` in `rt/c/pa68ffi.c`).
- An interactive engine may have started workers before a program asks.

## A frame larger than the margin

### The danger

Below every stack lies a guard. A frame larger than the guard would put its first store behind it, into other memory.

### What the emitter does

Where the stack pointer goes down by more than `probe_margin`, it goes down a page at a time and touches each page
(`sp_down`).

In a prologue that is a loop. For the stack arguments of a call it is written out.

A smaller step is one subtraction.

### What is left out

The row arguments of a C call, and the bounds of a generator. They would pass the margin only with thousands of them.

### Structures of great size

A structure is copied a word a line of text. A program that hands on a very large one makes a very large text.

`tests/limits/recursion_frame*.a68` have such frames: in a routine, in a task, in a thunk, in a constituent, for
arguments.

## Where a stack ends

### What it means

Inside compiled code, in a task or in an input of a session, it is a failure of that task or input. Elsewhere it ends
the program.

### How the handler knows

Every object registers where its code lies: two labels around its `.text`, and an entry of `.init_array` that hands them
to `pa_x_code_ranges`. That happens when a program starts, or when a session loads the object.

The handler of a fault (`may_unwind` in `rt/c/pa68par.c`) asks whether the address lies there.

Cold parts of routines, and the `main` of a C program, are not registered.

### Room for the runtime

The last part of every stack is the runtime's (`STACK_ROOM`). A poll, an `AWAIT`, the beginning of a group or of a
parallel loop that finds less is the end of that stack. So the runtime's own paths always fit.

On the main thread it is counted from where the stack truly ends, which the runtime reads from the system's map of the
process.

### The probe

Natively, every routine that is not bare reads its stack one `STACK_ROOM` below its frame, behind its prologue.

So the end is met in the routine's own code, where it can be unwound, and not in a helper that it calls.

Through C there is no such probe. There, the end can come inside a helper, and the program ends.

### Offers to a device

The host's part of an offer needs more than that room. A task whose stack ends there ends the program.

### How it is checked

`tests/tools/stackend-check.py`, with the programs of `tests/stackend` and `tests/limits`.
