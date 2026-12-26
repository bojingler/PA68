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

Without `--vec`, through C, and in the interpreters there is none.

### The start of a loop

With an entry, the native emitter makes the row of results with `pa_x_vec_new_row_d`, and runs the loop with
`pa_x_dpar_for_dev`.

If no device that runs bodies is attached, the loop is as it was, but for a load and a branch.

### The offer

The creator of the loop does the first iterations and measures them, as always. The rest is offered to the layer
(`pa_x_vec_body`), which asks in this order:

1. Does `offload` allow it?
2. Is there a device that runs bodies and is not set aside?
3. Does it do every format of the body exactly?
4. Does it reach every captured row and the result?
5. Is it faster than the host's workers, by the measured cost of an iteration and by what came back of the loop before?
6. Is there room for the working set? A loop is never cut into pieces.

A launch takes a bounded number of captures. A loop with more stays on the host, and the report counts it.

### Where the result is made

In the device's shared memory where there is room, and otherwise on the heap. It is on the heap at once where

- it is smaller than `min_shared`;
- nothing is offloaded;
- the model gave this loop to the host before, at about its length;
- a row the body reads lies where the device does not reach it.

Fresh pages of shared memory would make a loop on the host slower.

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

A driver that errs without contradicting itself cannot be told.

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
- the program gets a new row for the result, with the first iterations copied into it.

### A lost device

The program gets a new row, and the host computes the whole loop again. The bodies are pure, so nothing was lost by
that.

A captured row whose only copy lay on the device ends the program.

### The report

The line `bodies N:` says what became of every loop offered.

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

## Devices with shared memory

Such a device reads the captured rows where they lie, and writes the result where the program will find it. The
launch's copy of the captures has a buffer of its own on the device.

The layer writes the place of each row into that copy, as an offset from the least of the rows' elements. It tests on
the host that the places are those of the rows, as it does for copies.

## Devices with memory of their own

### Captured rows

Each must lie within one block of the collector. The layer

1. packs the ranges of all rows into one buffer;
2. writes the offsets into its copy of the record;
3. tests on the host that every place from the new descriptors lies in the buffer.

If the test fails, nothing is launched.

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
