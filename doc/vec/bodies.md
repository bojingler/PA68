# The bodies of `DPAR FOR` loops

How a loop runs on a device, for whoever changes it. Which bodies qualify is decided by the compiler
([Which bodies a device can run](../ir/devices.md#which-bodies-a-device-can-run)).

## The bodies of DPAR FOR loops

### The entry

A program compiled natively with `--vec` carries an *entry* for every loop whose body qualifies (`pa_vecbody` in
`rt/c/pa68vec.h`). It has

- the position of the loop;
- the texts for the devices, OpenCL C and PTX;
- the formats that the body needs, and its mix of operations;
- the kind of the result's elements;
- the captures of a chunk.

A pure routine that the program uses as a value has an entry of its own
([A loop that is handed a routine](#a-loop-that-is-handed-a-routine)).

Without `--vec`, through C, and in the interpreters there is none.

### The start of a loop

With an entry, the native emitter makes the row of results with `pa_x_vec_new_row_d`, and runs the loop with
`pa_x_dpar_for_dev`.

If no device that runs bodies is attached, the loop is as it was, but for a load and a branch.

### The offer

The creator of the loop does the first iterations and measures them, as always. The rest is offered to the layer
(`pa_x_vec_body`), which asks in this order:

1. Does `offload` allow it?
2. Which devices run bodies and are not set aside?
3. Which of them do every format of the body exactly?
4. Which reach every captured row and the result, [where they lie or by copies](#the-way-to-the-rows)?
5. On which is the loop faster than on the host's workers, by the measured cost of an iteration and by what came back of
   the loop before?
6. Which of these [has it done first](#among-several-devices)?
7. Is there room for the working set there? A loop is never cut into pieces.

#### What is launched

What is left of the loop goes to that one device whole.

A launch takes a bounded number of captures. A loop with more stays on the host, and the report counts it.

### The way to the rows

A device takes a loop in one of two ways.

| Way | Where |
|---|---|
| in place | every row that the body reads, and the result, lie in the device's shared memory |
| by copies | they lie in any blocks of the collector |

So a device with shared memory takes by copies

- rows shorter than `min_shared`, and results as short;
- rows of the heap: a `HEAP` row, the result of a loop that the host did, the copy that a task holds of a row;
- rows that lie in the shared memory of another device.

A local row, one on a stack, is reached by no device: nothing would keep it for a launch that is
[given up](#a-launch-that-is-given-up).

#### Rows that lie on a device

They come home before they are copied, by prefetches. The model counts these moves, and the loop waits for them alone.

Where they do not come within `launch_limit`, the host does the loop.

#### While the rows are read

A driver may read them after the call that queued the copy. Until the launch has ended, three things hold:

- the creator of the loop is parked, and a collection beside it finds the rows through its frame;
- no block of the collector moves;
- nobody writes a row that a body reads before the loop has ended.

### Among several devices

The loop goes to the device that will have it done first: the least of the device's *load* and the loop's own time there.

Of equal ones the faster by its rates, then the first of the list. So on equal devices a program with one task uses the
first alone.

The choice and the new load are one step under a lock. So two tasks that choose at once take two devices.

The next device is asked where nothing could be launched on the one chosen: its driver refused the text or memory, or
its budget was full. A device that was set aside meanwhile is not asked.

Behind a launch that went wrong, the host does the rest.

#### The load

It is the greater of two figures:

- the sum of what the model foresaw for everything in flight on the device, the library's operations too;
- the time since a launch was last seen to end on the device, while something is in flight there.

The second keeps loops away from a launch that hangs, long before `launch_limit` sets the device aside. What stays on
the host, a refusal and a wait given up are no signs of its life.

A figure is taken off by the task that added it, when it stops waiting for its launch. With one device no loads are
kept.

The load decides between devices alone. Whether a loop leaves the host is asked without it.

#### A loop divided

A loop whose rows two devices or more can copy may be divided. What the host has left is cut into contiguous ranges, one
a device, and each is launched as a [loop by copies](#loops-by-copies) of its own.

Every device gets the captured rows whole, for any iteration may read any element. Each writes a buffer of its own and
copies its part of the result home. So any iteration may be the cut.

#### The parts

A device begins behind its load, the copies queued before its own, and its own. From there on it takes a certain time an
iteration, with the result's copy. The parts are cut so that all end together.

The device that ends first alone comes first. Another joins only if the common end comes a twentieth earlier with it.

#### Whether it is divided

The loop is divided only where that end is a twentieth earlier than on the best device alone, and earlier than the
host's by the [margin](offer.md#the-model).

A device that reads the rows in place counts as if they lay there already. So a program that computes with the same rows
again and again keeps them on that device.

A device whose budget has no room, or whose system ends kernels as long as its part, has none.

[Few and long iterations](#few-and-long-iterations) are not divided: a part of them ends no sooner than the whole.

#### Before the parts are launched

Every part has all its memory before anything is queued. A device that refuses is left out, and the parts are cut anew.

#### The ends of the parts

The parts are waited for together, each with a `launch_limit` of its own. When one ends, its load and its buffers are its
device's again, whatever the others do. A device that failed or hangs is set aside there.

The marks of all parts are put together. Where a part was not done, the host computes everything from the first
iteration that is marked or belongs to such a part.

A part that has not ended keeps its buffers and the old row, and the program gets a new row with what is done. Behind a
lost device the host computes the whole loop.

#### One device that hangs

It has nobody to take its loops. Each one that is offered meanwhile waits until `launch_limit`, and only then does the
host do it.

### How long a loop takes there

The compiler counts the operations of one pass through the body. An inner loop counts once, however often it turns.

For a body without a loop of its own the count is all there is to do, and the model takes it at the device's rates.

#### A body with a loop of its own

There the count alone says little. The model scales it by a measurement: the host has done the first iterations, and
knows its own rates (`host.record`).

An iteration that took the host a thousand passes takes the device a thousand passes. Iterations that are unlike the
first ones are foreseen wrongly.

Where the host's rates are not known, nominal ones stand for them. A device whose system
[ends long kernels](backends.md#a-system-that-ends-long-kernels) then gets no such loop.

### Where the result is made

In the shared memory of the device that [takes `VEC` storage](offer.md#where-a-block-of-vec-storage-goes) where there is
room, and otherwise on the heap. It is on the heap at once where

- it is smaller than `min_shared`;
- nothing is offloaded;
- the model gave this loop to the host before, at about its length;
- a row the body reads lies outside that shared memory.

Fresh pages of shared memory would make a loop on the host slower.

### Few and long iterations

A device is fast because it computes many iterations at a time. A single one takes it no less than it takes a processor.

So in the model the iterations of a loop never take a device less than one of them took the host's thread.

A loop with at most `margin` times as many iterations as there are workers therefore stays on the host.

### Loops the host was given

They are kept in a table by the entry's address. A loop that has become much longer is offered again.

### Loops that came back

With each loop the layer keeps the part of its iterations that the host had to compute behind the launch, and what these
took.

The host computes them whoever gets the rest, so the model has their time on both sides. A device is asked only where
what it saves counts beside them.

The device has computed such iterations too, before it marked them. What its last launch took beyond what the model had
foreseen is charged to them, and to the device alone.

A loop that the host keeps for this reason alone is not seen on a device. So each such decision makes the part smaller,
and after some turns the loop is tried again.

### The launch

The task that launches waits parked. In a parallel clause, the other constituents do not go on meanwhile, as when it
computes on the host.

## When a launch does not succeed

### An iteration that the device would not give

The text *marks* it, and goes on with the others. Behind the launch the host computes the marked iterations alone, by the
program's own code, and writes over what the device wrote there.

So the values are the host's, and so are a failure's class, position and message. Of several failures the least index
counts, as in every loop: an iteration without a mark has the host's value, and did not fail.

A few marked iterations are computed where the loop's creator stands. Many dear ones are cut into chunks for the workers
(`compute_marked` in `rt/c/pa68par.c`).

A chunk is split while it runs where its iterations turn out dearer than the loop's first ones, as any chunk of a loop.

#### The marks

A launch has a block of the device's memory for them (`rt/c/pa68vec.h`):

- how many there are;
- the least of them;
- the room for their numbers, and the numbers in the order in which they were met.

The flag word says whether there is any mark. Without one, nothing more is read.

A list that contradicts itself or its head is not believed: a mark there twice, or a least one that is not the head's. The
host then computes the whole launch.

A driver that errs without contradicting itself cannot be told. Nor can one that lists fewer marks than it counts, where
the least one is not in the list: the head is believed there.

#### More marks than there is room for

A work-item that finds no room ends. The host then computes the loop from the least mark on.

That is enough: whatever the work-item leaves lies behind its own mark.

#### In shared memory

The parts of the result that the host will write come home first, by prefetches. The loop waits for these alone, and not
for what other tasks have queued on the device meanwhile.

A device that is lost then is one lost [during the loop](#a-lost-device).

### A launch that is given up

It did not end within `launch_limit`, or failed. It may still run later, and must then find storage that lives:

- the layer keeps its record, the blocks it reads and its result until the device has ended it;
- the program gets a new row for the result, with the first iterations copied into it. Where the old one lies in the
  device's shared memory, the host computes them again: a device that does not answer is not read.

### A lost device

The program gets a new row, and the host computes the whole loop again. The bodies are pure, so nothing was lost by
that.

A captured row whose only copy lay on the device ends the program.

### The report

The line `bodies N:` says what became of every loop offered.

A line says how many loops were divided among devices, and into how many parts.

The next counts the iterations that a device did, and those it gave back to the host. A loop that fails, or is cancelled,
may end before the host has computed all of these.

## The text for a device

| Text | Written by | For |
|---|---|---|
| OpenCL C | `src/backend/openclc.a68` (module `OPENCLC`) | the devices of `opencl`, the simulated device |
| PTX | `src/backend/nvptx.a68` (module `NVPTX`) | the devices of `cuda` |

`pa68ir --vec-texts` prints both. They compute the same values, and give up at the same iterations.

### Its shape

The text has a kernel `pa_vecbody` with the same parameters for every body: the launch's copy of the captures, the base
of the rows, the result, the flag, the marks, and the range of iterations.

In OpenCL C the body is a function beside the kernel, in PTX it stands in the kernel's loop.

Each work-item takes iterations by the stride of the grid.

### Rows

A captured row is its descriptor. The text forms the place of an element as the host does, behind a test of every
subscript against its bounds under every set of checks. So no launch reads outside its rows.

### Values and marks

The text computes the host's value where that is a plain value. In every other case it marks the iteration:

- a check that fails, or a subscript outside its bounds;
- a division by zero;
- a conversion that the result's mode cannot hold;
- every NaN;
- under the real check, every value that is not finite.

A mark too many costs time and changes nothing. So a text marks at every doubt.

### Exact arithmetic

- In OpenCL C integers compute in unsigned forms.
- Short reals compute in binary32, everything else in binary64.
- The OpenCL C text begins with `#pragma OPENCL FP_CONTRACT OFF`, and is built with the options of the library's kernels
  and `-w`. `tests/tools/devtext-check.py` holds that.
- In PTX every operation of reals names its rounding (`.rn`). No form is approximate, and none flushes small values to
  zero.

### Bits

A shift by the width or more leaves nothing, and one by a distance below 0 goes the other way.

OpenCL C takes a distance modulo the width, and PTX clamps it. So a text tests or limits the distance first.

A place of `ELEM` outside the width marks the iteration under the bounds check, and is `FALSE` without it.

### Integers and bits of 128 bits

A text keeps one as two words of 64 bits: in OpenCL C a structure `pa_wide`, in PTX two registers. So these modes ask for
no format of a device.

- A sum has the carry that the comparison of the low words tells.
- A product is made of the words, and is no integer where that of the magnitudes is none.
- A quotient is the hardware's where both magnitudes have one word. A divisor of 32 bits divides digit by digit, any
  other by shift and subtraction.

The product, the quotient and the shift are functions in front of the body. A text has only those that its body calls.

### The driver's messages

In OpenCL `-w` keeps a driver from writing about warnings on the program's error stream. The build log is never read
into the program's streams.

A text that a driver refuses is a defect of the module that wrote it. NVIDIA's OpenCL then writes a line on the error
stream that no option stops.

### A body without a text

An instruction that one of the two modules has no form for gives no text of that kind. The loop then runs on the host
where a device would need it.

## A loop that is handed a routine

A body may call a pure routine that it captures: a parameter of the routine around the loop, as in `map_real (a, f)`, or
one that is declared there. Only the launch knows which routine it is.

So `rt/c/pa68vec_hand.c` puts the texts together before the loop is offered. The result is an entry like any other, and
neither the backends nor the scheduler tell the difference.

### What is compiled

With `--vec` every object has a table of its pure routines that are used as values (`pa_vecroutine` in
`rt/c/pa68vec.h`), and registers it when it is loaded. A routine's line has

- the address of its code, by which a routine value is recognised;
- its texts, or the reason why it has none;
- the kinds of its parameters and of its value;
- what it reads around itself, and which routines it calls.

The entry of a loop says of each call where the routine's value lies, and what goes in and comes out.

### A block, not a function

A routine stands in the text where it is called, as a block with its operands in variables. The drivers' compilers make
the same machine code of it as of an expression written there.

A function of the device's language would cost a call.

The routine's names end in the number of the call, so that a routine may stand in one text twice.

### The marks

The compiler writes the texts in parts. Where something is put in, a mark stands between two backquotes, a character
that neither language has:

| Mark | What comes there |
|---|---|
| `H` | the functions that the blocks apply, each once |
| `D` | the registers of the blocks (PTX) |
| `P` | what the blocks load once, before the loop (PTX) |
| `B1`, `B2` | the block of the text's first call, of its second |
| `C1`, `C2` | the number of that call in the whole text |
| `N` | the number of the block's own call |
| `E`, `E+24` | a place in the text's own part of the launch's record |

A routine's text has its functions, each behind a line `G` with a key, then its registers behind `D`, its loads behind
`P`, and its block behind `K`.

The key holds the checks: two routines with other checks have functions of their own.

### What a routine reads

Constants and rows around the routine go with the launch, as captures do. So do those that a body reads itself, where
the optimiser has put a routine in place.

The creator of the loop reads them when the loop starts, and writes them behind the loop's own captures. No frame is read
later.

So a launch that was given up may outlive the routine and everything around it.

| The routine was made | Why what it reads is there when the loop starts |
|---|---|
| in the outermost range, or in a module elaborated once | the frame lasts for the run |
| in a routine, and may outlive it | its values were kept with it on the heap |
| in an activation that has not ended | the loop runs inside it |

### What is remembered

A text is kept by the loop and the routines it was handed, not by what these captured. Two closures of one routine text
share it, and each launch has its own values.

An object's table lies in its read-only data and is never unloaded. That holds for the inputs of a session too, so a
routine declared again is another routine.

### When the host keeps the loop

If one of the routines has no text, the loop is the host's, and no device is asked.

| The report says that the loop | |
|---|---|
| calls a routine, with the reason why no device runs that one | the reasons are those for bodies |
| calls a routine that calls itself | also by way of others |
| calls routines that call each other, too deep | the bound is 4 |
| and its routines make too many calls | the bound is 8 in all |
| and its routines capture too many values | 64, the bound of a launch |
| and its routines capture too much | 8192 bytes in the launch's record, where a row takes the more the more dimensions it has |
| calls a routine that was compiled without `--vec`, or that is not pure | |
| calls a routine that has no value yet | the host fails there |
| has been handed more lists of routines than it may have texts for | 64 for a loop, 256 for a program |

A list has two routines or more. A loop that calls one routine is not bounded: it has as many texts as the program
hands it routines.

Each message names the loop by its place in the program, and the routine too where the reason lies in one. The report has
sixteen of them, and says how many reasons more there were.

### What it costs

Every list of routines is a text that the driver compiles at its first launch. The choice between host and device does
not count that.

## Loops in place

The device reads the captured rows where they lie, and writes the result where the program will find it. The launch's
copy of the captures has a buffer of its own on the device.

The layer writes the place of each row into that copy, as an offset from the least of the rows' elements. It tests on
the host that the places are those of the rows, as it does for copies.

## Loops by copies

### Captured rows

Each must lie within one block of the collector. The layer

1. packs the ranges of all rows into one buffer;
2. writes the offsets into its copy of the record;
3. tests on the host that every place from the new descriptors lies in the buffer.

If the test fails, nothing is launched.

### Their buffers

One holds the rows, one the captures, one the result. They count against the device's budget as long as the launch
lasts, beside the granules of shared memory.

- On a device with shared memory the scheduler makes room for them, as for any computation.
- Two loops that fit one by one and not together do not wait for each other. The second goes to another device, or to
  the host.

## Making a text ready

### When

The text is built at the first launch that the model chose, while the creator is parked. The driver's compiler takes the
longer the more statements a body has, and that first launch pays it.

A second worker that wants the same text waits for it, until its own limit has passed since the build began. Then the
host has its loop, and the build goes on.

| Outcome | What follows |
|---|---|
| the driver does not take the text | the host runs the body, and the device stays |
| memory is refused for the build | the same, and a later launch builds again |
| the device is not idle in time | the same, and a later launch looks once |
| another worker has not built it in time | the same, and the build goes on |
| the device is lost | the host computes the whole loop |

### Waiting for an idle device

A driver loads a program behind everything that its context runs. Behind a kernel that never ends, the load never
returns. So the backends begin it only where nothing runs.

The wait has a limit: the time that the host would take for the loop, and at most `launch_limit`. It ends at once where
the device is set aside.

The limit is for waiting. The time that the driver's compiler takes counts neither against it nor in the model.

## Where the simulated device runs a body

`sim.bodies` of its record chooses the form.

| Value | The body is |
|---|---|
| `host` | the program's own code, on the device's thread |
| `openclc` | the text, compiled as C by the system's compiler behind `rt/c/pa68vec_oclc.h` |
| `strict` | the same, with every access held to the launch's places, and a trap at a signed overflow |

### What each shows

With `host`, the values are the host's by construction. So that form tests the path: the reach, the plan, the wait, the
marks. The other two test the text.

`host` takes no loop that is [handed a routine](#a-loop-that-is-handed-a-routine). The program's own code reads the
routine's surroundings from their frames, and a launch that was given up may outlive these.

### Compiling a text

The C compiler is `PA68_SIM_CC`, or else `cc`. It runs once for a text in a process, with a limit of time, in a
directory of its own under `TMPDIR`.

A short real takes the short form of a function there too, as in OpenCL C: the text sees `<tgmath.h>`.

### The thread

It has a machine stack with a guard, and a data stack. Every failure on it marks the iteration, also the end of either
stack, and the thread goes on behind it. Nothing there ends the program.

### At the end of the program

Nobody waits for a launch that nobody waits for. The report counts it as it stands.

### Collections

The layer collects only where native code collects: the start of such a program sets a word for it
(`pa_native_collects`).
