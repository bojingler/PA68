# Checking a device: `verify`

With the word `verify` in the list of devices, the processor does again whatever a device has done, and compares. A
program that gives doubtful results with a graphics card is run this way once.

## How to use it

```text
PA68_VEC=cuda,verify ./prog
```

At its end the program says on the standard error:

```text
pa68 vec: verify: 214 computations compared, 0 different
```

### The word alone attaches nothing

`PA68_VEC` takes the place of the list that was recorded in the program. So `PA68_VEC=verify` names no device, and the line
says that 0 computations were compared.

To check a card, name it beside the word: `PA68_VEC=cuda,verify`.

### Nothing was compared

The line comes with 0 too. Then no device has done anything, and the run says nothing about the card.
[The report](../vec.md#the-report) says why: `PA68_VEC_VERBOSE=1`.

### What is compared

- An operation of the library that a device did, whole, in pieces, or its part of a divided one.
- The iterations of a loop that devices gave. Those that a device [would not give](bodies.md#an-iteration-that-the-device-would-not-give)
  are the processor's from the beginning.

Every bit counts. A zero with another sign is a difference, and so is another value that is no number.

## Where a device was wrong

### What the program gets

The result of the processor, for the whole computation. So the output is right, whatever the device gave.

The device is not used again in that run. Other devices go on.

In [the report](../vec.md#the-report) that device is `set aside: the host's result of a computation was another (verify)`, and an
operation of the library counts under `the host's result was another (verify)`.

### What is said

A line for each difference stands before the last one:

```text
pa68 vec: verify: DIFFERENT: the loop at prog.a68:9:22, on cuda 0 "NAME": element 1055 of 200000: the device 16r3ff0000000000001, the host 16r3ff0000000000000
```

It names the computation, the device, the first element that differs, and both values by their bits.

For an operation of the library it says where in the program its rows were made.

### Where the processor has no value

A division by zero in an iteration fails the program. Where a device gave a value there, the program fails as it does
without devices, and the line says of the processor that it `has no value there`.

### Many differences

The lines of 64 differences are kept. Further ones are counted, in a line `and N differences more`.

## The last line

| The line | What it means |
|---|---|
| `N computations compared, 0 different` | every computation of a device was looked at, and each was right |
| `N computations compared, K different` | K were wrong, and the processor's results were used |
| `INCOMPLETE: M computations were NOT compared (no memory), and nothing is known of them; ...` | there was no storage for a second result: of those M nobody knows whether they were right |

A run whose line begins with `INCOMPLETE` has not shown that the device is right, even where it ends with `0 different`.

### When it comes

At every end that PA/68 makes itself:

- the end of the program, `stop`, and a failure;
- an exhausted stack or memory, and a lost device (status 71);
- an end that a C function makes with `exit`.

A session says it once, at its own end.

### When it does not

- The program ends by a signal, by `_exit` or `quick_exit`, or a C function puts another program in its place (`exec`):
  nothing of PA/68 runs then. `./prog | head` ends so, when `head` has its lines and closes the pipe.
- The program has closed its standard error.
- The child of a fork ends: its parent says the line.
- The list is refused. Then nothing is attached either, and the report says so.
- The reference interpreter, and a session that interprets: they use no device.

So a run without the line has not been checked.

### Who reads it

Give the standard error a file, or a pipe that somebody reads. The program waits at its end while nobody takes its lines.

## What it costs

A computation takes the time of the device and that of the processor. A loop needs storage for a second result besides,
and an operation of the library a little more stack.

The rows that the processor reads come home for that, and go back to the device before the program goes on.

Without the word nothing is compared, and nothing is kept for it.

### The same work goes to the device

What a program computes on a device does not depend on the word: neither the choice of the device, nor the cuts, nor the
places of the rows. So a fault shows in the checked run too.

Only the clock is another. Where [the choice hangs on measured times](place.md), it can fall otherwise.

## What it cannot see

### Which side is wrong

The processor is taken to be right. A fault of the processor, or of the machine's memory, is told as the device's.

### A row that nobody reads on the device

The processor reads the operands where they lie, so they come home between two computations. A fault of the device's memory in
a part that no computation reads there may go unseen.

### An operand that arrives wrong

Where rows are copied to the device, the processor computes from the original, and a wrong copy shows. In shared memory both
read the same bytes. A row that was changed on its way there is wrong for both.

### The way home behind the comparison

The result stays where the device put it. If it is changed when it comes home later, nothing compares it again.

### Damage beside the result

A faulty computation may write into its operands as well. The difference is told, but the processor then computes from
the damaged operand too.

`verify` finds a fault. It does not repair the program's data.

### A fault that comes seldom

A run with 0 different says that this run was right. It says nothing of the next one.

## The second computation

It is the ordinary one of the processor: the same code that computes where no device is there, by as many workers.

Its result lies where the program cannot see it. A cancelled task gives it up.

### Calls that come meanwhile

While the program waits for the second computation it serves callbacks of a C library's threads, as in any loop. What
their routines compute on a device is compared for itself.

### Loops that call C functions

No C function is called a second time, because no device takes a loop that calls one.

### In the log

With `PA68_VEC_VERBOSE=2` the scheduler's log has the lines `lies`, `again` and `verify`: what lay on a device before the
processor read it, what went back there, and each verdict. [The judge](scheduler.md#the-judge-of-the-log) works them out
again.

## For the tests

- [The simulated device](simulated.md#wrong-values) gives wrong values on demand, and so do
  [the stand-ins for the drivers](backends.md#what-can-be-asked-of-them).
- `PA68_VEC_TUNE=verify_room=BYTES`: there is no storage for a longer second result of a loop.
- `rt/c/pa68vec_look.h` and `rt/c/pa68vec_look_loops.h` compare, `rt/c/pa68vec_told.h` says the lines.
