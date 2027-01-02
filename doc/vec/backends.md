# The backends: OpenCL and CUDA

How the drivers are used, for whoever changes it. Use is described in [Vector storage and devices](../vec.md).

## What a backend is

A backend is a table of entries that the layer calls: attach, allocate, copy, launch, wait, and others
(`rt/c/pa68vec.h`).

| Backend | Source |
|---|---|
| OpenCL | `rt/c/pa68vec_opencl.c` |
| CUDA | `rt/c/pa68vec_cuda.c` |
| the kernels of both, as text | `rt/c/pa68vec_kernels.c` |
| the verification | `rt/c/pa68vecverify.c` |
| the loops that it runs | `rt/c/vecloops.a68`, `rt/c/vecloops.awk` |
| [the simulated device](simulated.md) | `rt/c/pa68vec_sim.c` |

### Rules for all of them

- A driver's library is loaded only where the list names it. Nothing else of a vendor is needed: no header, no compiler.
- No kernel runs when a device is attached. The kernels run first in `pa68devices`, in a child with a time limit.
- Nothing waits for a device where the layer must not wait.
- No launch is given an address outside the blocks that the driver handed out.
- At the end of the program, what the process holds goes with it. A release would wait for the queue.

### Waiting for a launch

Whoever waits looks again and again at first, for a short launch has ended by then. Then it sleeps between
the looks: a small fixed part of the time waited so far, within bounds.

So the end is seen late by a small part of the launch's own length, however long it is. That matters beyond the wait:
what a launch is seen to take says how fast the device is.

Linux may end a sleep later than asked, by the timer slack of the thread. It is small while the thread sleeps, and what
it was as soon as anything else runs there.

## The kernels

They compute what the runtime's kernels on the host compute, bit for bit: the operations of `ROWS`, and the sums by
`PARALLEL`'s tree.

### What keeps the bits

| Rule | OpenCL C | PTX |
|---|---|---|
| no product is fused with a sum | `#pragma OPENCL FP_CONTRACT OFF` | the `.rn` form of every operation |
| a quotient of short reals is rounded correctly | `-cl-fp32-correctly-rounded-divide-sqrt`, and no other option | never `.approx` or `div.full` |
| values below the normal range are kept | asked at the verification | never `.ftz` |
| integers wrap, and an overflow is seen | unsigned forms, with the host's tests | two's complement, with the host's tests |

### The tree

A work-group sums one node, level by level, with every value read before a barrier and written behind it. The roots are
a complete tree, summed by the same kernel.

### The flag

An element that the device would not give raises the launch's flag word:

- a NaN, whose bits are the device's;
- a result that is not finite, under the real check;
- an integer overflow, under its check;
- an `ENTIER` or `ROUND` beyond the integers.

The library's text then does the computation.

### The marks of a loop's body

A body's text also [marks the iteration](bodies.md#the-marks). The backend keeps blocks for the marks of its launches.
One that no iteration wrote to serves the next launch as it is, any other gets a new head first.

Behind a launch whose flag is raised the wait reads the head, then as many numbers as it names.

## The verification

One routine serves every real backend, through the backend's own entries. So the kernels of the library's operations are
verified as the layer will use them.

### What it tries

- copies there and back;
- every operation over every class of values, against the host's kernels, bit for bit;
- the tree at lengths around every boundary of its nodes, with values of unlike magnitude, where another tree gives
  other bits;
- the flag, by one case for each reason;
- short reals: a quotient, a product below the normal range, a product followed by a sum, and what is rounded to them
  from reals and from integers;
- the square roots of both sizes, near the middles between two values among others;
- every operation of a loop's body, by loops;
- for CUDA, managed memory.

### The loops that it runs

The text of a loop's body has operations that no kernel of the library has. `rt/c/vecloops.a68` is a program of such
loops, which hold every operation that a body may have, in every size.

Some hold several operations that a driver's compiler may take for one: a product and a sum, the lesser and the greater
of two values, a quotient by a constant, a rotation.

#### Whose texts they are

The build has the compiler write both texts of each loop, as it does for a program, and puts them into `pa68devices`. No
other program holds them, and nothing of them is in the repository.

At the first use of a device each loop is tried by one text, four small ones by that under the checks of overflow and of
reals. `--verify` tries every loop by both, with more operands.

#### What is right

The same OpenCL C texts, compiled by the build's C compiler as `rt/c/pa68vec_oclc.h` reads them, compute on the host what
a device has to give. The iterations it may not give are compared too.

#### The operands

Each row has a class, which the source names: values of every kind, and those at which the operations of that row go
wrong.

So a shift has distances beyond the width, and a product and a sum leave the last bits of the product.

#### How long they take

The driver compiles the texts at the first use of a device, several at a time. That is the greater part of what the loops
add to the verification.

### What a wrong result means

| What is wrong | What the record says | What stays |
|---|---|---|
| an operation of integers, bits, truth values or characters, or a mark | `state.verification = failed: ...` | nothing: the device is not used |
| one of `REAL` | `binary64 = none` | what needs no `REAL` |
| one of `SHORT REAL` | `binary32.round = other` | what needs no `SHORT REAL` |
| a square root | `binary64.sqrt` or `binary32.sqrt = approximate` | loops without that root |
| the driver takes none of the texts, or not all | `code.ptx = none`, `code.opencl_c = none` | the library's operations |

A text that needs a format the device has not is not asked of the driver. Beside `none` a line `refused = ...` has the
text that the driver did not take, and what it said.

`pa68devices --verify` names the loop, the operation, the operands of the first difference, and both results bit by bit.

### What it measures

The latency of a launch, the copies, the bandwidth of the device, its rates, and for shared memory the moves and faults
both ways.

### The version

A backend's version names a hash of its kernels, of the verification and of the texts of its loops. Facts that were
verified otherwise are not taken: a compiler that writes other texts has every device verified anew.

## The pool

Both drivers free memory only when nothing of the device runs. On a busy device that may be never.

So the backends keep what a launch used (`rt/c/pa68vec_pool.h`), and give it to a later one that needs as much or a
little less. The budget counts what the driver has given, kept or in use.

### When a block serves again

- A block is taken again as soon as its launch has ended.
- A block of a launch that failed behind something it had queued waits until nothing runs.
- That is known from the last thing queued, whatever became of the launch it belongs to.
- Where the budget has no room, blocks go back to the driver if nothing runs. Otherwise any larger free block serves.
- Where none does, memory is refused, and the next device or the host does the work.

## How far a device has come

Whoever has waited for a while asks the backend whether the device [goes on](offer.md#a-launch-that-does-not-begin): its
entry `steps` yields a number that rises with what the device has come past.

Both drivers' backends count the events of launches, copies and moves (`rt/c/pa68vec_steps.h`), whichever task queued
them. The events are looked at only when somebody asks, so a launch pays for two places in a table.

The moves home are counted once more by themselves: launches may go on beside a queue of moves that stands still.

## The OpenCL backend

### Attaching

`libOpenCL.so.1` is the loader that finds every vendor's library. Every device of every platform is asked for its
record. The backend makes a context, two queues in order, and the program of the kernels.

A device without binary64, or whose program does not build, is set aside.

### Memory

The device's own, with copies around each computation. OpenCL does not tell what is free, so the default budget comes
from the total.

A buffer that the driver refuses, also at the first kernel that uses it, is memory refused. The device stays.

### Two queues

| Queue | For |
|---|---|
| the launches' | the kernels, and reads of the flag and the result into pinned memory |
| the transfers' | copies to the device, and reads for which no pinned memory can be had |

### Why

NVIDIA's OpenCL does a transfer of ordinary memory within its call, behind everything that its queue holds. A read into
pinned memory is queued and returns. A copy on a queue of its own does not wait for another computation.

### Waiting

The wait polls the last read's event, then the event of every command of the launch before it. OpenCL leaves open what
follows a command that failed.

A driver may say of such a command a little later that it has ended: NVIDIA's does now and then. It is waited for, and
only an error's code is a failure.

### What a refused launch leaves

A command only stands in its queue until the queue is flushed. So the backend flushes and keeps the event of the last
command, also where the next one was refused.

Else the old commands would run at a later launch's flush, over buffers that serve that launch by then.

A flush can be refused too. It is made again before the next launch, and by whoever waits, until it is taken.

### Releasing buffers

NVIDIA's release of a buffer waits for every kernel of the context. So a buffer is released only when the last command
of both queues has ended. Before that it lies in [the pool](#the-pool).

### Threads

Setting the arguments of a kernel and queueing it are held together by a lock. OpenCL's kernels are not safe between
threads.

### The text of a body

NVIDIA's `clBuildProgram` waits for every kernel of the context. So the backend builds where nothing runs, and holds the
lock of the queue over the look and the build.

What other tasks queue meanwhile stands behind the build. Between two looks the lock is free.

The verification builds its texts side by side, before anything is queued. It is alone on the device (`alone`), and its
builds hold no lock.

### What the driver answers

| Answer | Outcome |
|---|---|
| success | the result is the program's |
| `-4`, `-5`, `-6`, `-61` | memory refused; the device stays |
| `-2`, `CL_DEVICE_NOT_AVAILABLE`, and `-1121`, `CL_CONTEXT_TERMINATED_KHR` | the device is lost, with nothing of the program's |
| any other error | the device is set aside; nothing is lost, for the host holds every value |

## The CUDA backend

### Attaching

`libcuda.so.1` is the driver's own library. The backend needs that of CUDA 9.2 or later.

Each entry is taken by its newest known name, or else by an older one. A driver that lacks an entry the backend needs
gives no device, and the report says which entry.

The backend retains the device's primary context, makes two streams, and has the driver take the PTX.

Every entry runs between `cuCtxPushCurrent` and `cuCtxPopCurrent`. So a program's own use of CUDA through `NEST C` finds
its context as it left it.

### The driver's version

Facts are kept for one version of the driver. It is the release in the name of the library's file, with the number of its
interface.

Under WSL that name has no release. There the management library beside it is asked, `libnvidia-ml.so.1`. Where it gives
none, the size and the time of the library's file stand for the release.

The question is put in the program itself, at its start, for the kept facts are taken by its answer. It has no time limit:
a management library that hangs holds up the attaching.

### Managed memory

Where it is verified, the device's domain of the collector takes its arenas from `cuMemAllocManaged`, and `VEC` storage
lies there.

The driver moves pages under faults of the host and under system calls. So nothing is protected, and nothing comes home
before a C call.

Where the driver does not let the host touch such memory while a kernel runs, it is not used. That is so on Windows and
under WSL: the device has memory of its own alone.

`cuda:copies`, and every program compiled through C, use the device's own memory with copies.

### The host's own pages

Some drivers let a device reach them. The backend never does: kernels over such pages have brought drivers to a halt.

### Clearing

The collector clears the block of a generator, which the program may read before it writes it. The host does that, and
it brings the block's pages home.

A result's block is not cleared. The device, or the host in its place, writes every element before anyone can read one.
So the block costs no move where it lies on the device already.

A freed block is not discarded: it is handed out again first.

### Pages without their contents

What the pages of a result held is of no use to a launch that writes them whole. Where they lie at home, the driver can
give the device others and move nothing.

The backend has one call for that, `cuMemDiscardAndPrefetchBatchAsync`, queued before the launch. The driver's two
separate calls for the same lose results: the discard may take effect behind the prefetch.

`pa68devices` proves the one call by values, for every device and every version of the driver. With a wrong element, a
refusal or no such call the record says `shared.renew = no`, and the pages are moved as any others.

### Launches

- The copies have a stream of their own, which a launch waits for by an event. Where the driver refuses the event, the
  launch asks for it again, or is refused.
- The flag is a word of pinned memory that the kernels write.
- The marks lie in the device's own memory: an atomic operation on the host's is not one for the host.
- What a computation has moved home for the host goes by the copies' stream, where no kernel stands before it. The host
  waits for these moves alone.
- An event before the kernels and one behind them say when a launch began and ended.

### A system that ends long kernels

Some systems end a kernel that runs too long, and the program's context with it: Windows, and Linux where the card drives
a screen. The driver says whether, not after how long.

Such a device has `limits.launch_time = 1` in its record, in seconds. A loop that [the model](place.md#on-a-device)
puts beyond it is not launched there, whatever `offload` says.

Another device or the host does it, and the report says `longer than a launch may take there`.

`pa68devices --set` changes the figure for a device whose facts are kept, and 0 takes the bound away.

#### A kernel that is ended all the same

It sets the device aside. Of a loop by copies the host has everything, and does it again.

What such a system leaves of rows in shared memory is not known. The driver reports a failure, no loss, so the program
goes on with what it finds there.

### The text of a body

The driver's compiler makes an image of the PTX (`cuLinkCreate` and the entries beside it), and waits for nothing that
runs. The image is loaded as a module.

A load waits for every kernel of the context, and so does an allocation of another thread beside it. So the backend loads
under the lock of the queue, where both streams are idle.

An image that could not be loaded is kept for the next launch.

### Releasing memory

A free waits for every kernel that runs. So memory is given back only when both streams have been seen idle, under the
lock of the queue.

An arena goes at the next launch or allocation, the device's own memory from [the pool](#the-pool).

### What the driver answers

| Answer | Outcome |
|---|---|
| 2, 801: no memory, not supported | memory refused; the device stays |
| 700, 702, 714 to 719, 721: what a kernel did | the device is set aside at whichever call tells it, and nothing is lost |
| 46, 214, 220, 226, 709, 710, 810, 911: what the hardware or the driver did | the device is lost |
| any other | the call failed; a launch or a copy that fails sets the device aside |

#### Who did it

NVIDIA says of nearly all in the two middle rows that no call of the process succeeds any more (CUDA Driver API,
`CUresult`). It says nothing of what lies in managed memory then.

Behind a kernel that failed the host read every word there, and wrote it. So the program goes on from the rows. NVIDIA
does not promise that.

Where a driver takes the rows along, one word in `rt/c/pa68vec_cuda.c` makes each of these a loss (`BY_A_KERNEL`).

Behind an error of the hardware nobody can trust what the device held.

#### Every answer is heard

The call that tells of a loss may be one whose caller wanted memory, an event or a release. So in both backends each name
of the driver's calls is a macro.

It hands the answer to `heard`, which notes a loss, and a context that a kernel ended, whatever the caller makes of it.

`tests/tools/heard-check.py` reads the source: no call is made otherwise.

### What a lost device held

Two sources are asked, and either is enough for the end of the program.

#### The host's page table

The driver takes a page out of it when the page goes to the device, whoever asked for the move. So a page that is missing
may have been on the device alone, or the host has never touched it.

A page that is there proves nothing. The program may have read it since the loss, and what it found then is not known.

#### The scheduler's belief

It knows what the runtime moved to the device, and which moves home were seen to end. It sees neither the host's faults
nor what the driver moves by itself.

So a row that a device has computed, and that the host has only read since, may count as lost though it is at home.

#### What ends the program

A block in use with a page that is missing, or with a part that is believed on the device or on its way home.

A row that the program read between the loss and the driver's word of it, and has dropped since, leaves no trace here.

#### The end of a run

Before a run ends that has not failed, it asks the library, through the backend's entry `gone`. It asks each device from
whose work in shared memory the program has gone on.

Rows that were moved to a device count as work there, also where no launch followed.

CUDA's answer comes from `cuStreamQuery`, which waits for nothing.

A device that is lost then, or was lost before, makes the run a failed one. An operation or a loop that itself met the
loss does not count: the program has had nothing of it.

A backend without shared memory needs no such entry: what a copy brings home is checked where it arrives.

#### What a user can do

`cuda:copies` holds no value on the device alone: a result is home before the program goes on, and a loss behind that
takes nothing with it.

#### What the runtime reads there itself

- The value of a sum: read, and then the driver is asked. Only where the device is not lost by then does the value count.
- Nothing of a device that does not answer. The first iterations of a loop that was given up are computed again.

#### The table

The host's page table is read from `/proc/self/pagemap`. Where it cannot be read, no page counts as mapped. Nor does one
on a machine whose host maps the device's memory in place.

### Why there is no `where` and no `advise`

The scheduler would like to ask where a page lies. The driver does not tell:

- it gives the advice in force and the target of the last prefetch, not the place;
- the host's page table answers only where no advice was ever given, and a page it lacks may be new instead of away;
- under read-mostly advice a granule can be split between the sides;
- an answer read while a move is queued is soon wrong.

So the scheduler keeps its own belief there. An entry that answers must first be tried under advice, with a queued move,
and with a granule that is split.

## Drivers for the tests

`tests/native/fakeocl.c` and `tests/native/fakecuda.c` are stand-ins for the drivers' libraries, found first through
`LD_LIBRARY_PATH`. So the use of a driver is tested on every machine, and no check opens a real driver by accident.

### What they do

- They compute each kernel by a model of it, and wait where a real driver waits.
- They run what is queued on threads of their own. OpenCL's runs nothing before a flush, or a wait that implies one.
- By a word, OpenCL's leaves a write or a read standing in its queue too, and touches the program's memory only when it runs.
- The CUDA stand-in loses with a device what lay on it alone: a value read there later is wrong.
- They compute a body from its text. For PTX that is an interpreter, `tests/native/ptxrun.h`.

#### What ends the run

- They abort with `STRICT` where a kernel, a copy or a prefetch is given an address that they did not hand out.
- They abort where a buffer is released too early, or a context is not given back.
- They abort where a body reads or writes outside the captures, the rows these describe, the launch's part of the result,
  the flag and the marks.
- They abort where a launch is given marks that hold those of another.
- They abort where a launch names a buffer that work of another, still to run, reads or writes.
- They abort where the child of a fork calls one of their functions.
- The CUDA stand-in aborts where a body is loaded while something runs.

### What can be asked of them

`PA68_FAKE_DRIVER` makes them do what real drivers do now and then: no device, no binary64, refused memory, a kernel
that fails or never ends, wrong arithmetic, one wrong bit in a kernel's results, a lost device.

They can also run a loop's body over few work-items, so that each has many iterations. Both can answer as the drivers do
on Windows.

Without the pragma, the option or the `.rn` forms, they fuse and approximate as NVIDIA's compilers do.

The CUDA stand-in can refuse [pages without their contents](#pages-without-their-contents), or give them too late or
too wide.

#### A loss at every moment

`lost_after:N` takes the device away behind the program's N-th call of the driver. So every moment between two calls can
be tried.

`failed_after:N` ends the context there, as a kernel that fails does, and takes nothing. `lost_word:K` and
`failed_word:K` choose the error that tells of it.

#### One wrong operation

`form:FORM` has the CUDA stand-in do one form of a PTX instruction wrongly in the texts of loops, once in eight times.
Other words round a product and a sum once, or take small values for zeros (`tests/native/ptxrun.h`).

For OpenCL's stand-in `tests/tools/wrongcc.py` changes the texts before the C compiler sees them.

#### Texts that are kept

OpenCL's stand-in keeps what it has compiled for `pa68devices` in a directory beside it, as drivers do. The name of an
object there is a hash of the text and of everything it was compiled with.

#### Several devices

The CUDA stand-in can be two devices, each with a context of its own. It aborts where a stream, a kernel or memory of
one is used under the other's.

The two stand-ins are one device seen through two libraries. By a word they are two.

`tests/native/fakenvml.c` stands in for the management library that tells the version of a driver.

### Managed memory

The CUDA stand-in maps it twice, as the program sees it and as the device does. `tests/native/fakecuda_test.c` holds it,
step by step, to what a real device does. The head of the file says where it differs.

No card has been lost for these tests. What the stand-in leaves of such a card's memory is the worst that a driver may do.

### OpenCL's queues

`tests/native/fakeocl_test.c` holds that stand-in to the specification: what a flush runs, in which order, and what waits.

## The CUDA Toolkit as a judge

The runtime never needs the Toolkit. Where it is installed, it judges the backend.

It is looked for in `CUDA_TOOLKIT`, `CUDA_HOME`, and `/usr/local/cuda`. A part that lacks it says "not tried".

### Without a device: `make check-cuda-tools`

| Tool | What it holds |
|---|---|
| `tests/tools/ptx-check.py` | the text: every operation names its rounding, and no approximate form stands there |
| the same, with `ptxas` | the text is valid for several architectures, and its machine code is the same whether contraction is allowed or not |
| `tests/tools/ptxbody-check.py` | both, for the texts of the tests' bodies |
| `tests/tools/cudah-check.py` | our declarations of the driver's entries, numbers and structures against `cuda.h` |

### With a device: in `make check-vec-device`

- `tests/tools/sanitizer-check.py` runs every kernel under `compute-sanitizer`, over buffers of exactly the elements
  that it may touch.
- `tests/tools/vecdriver-check.py --sanitizer` runs the programs so.

Both read the kernel's log before and after, and stop at any new line of the driver.

### What it does not judge

The OpenCL C kernels and texts, which the driver compiles at run time, and the declarations of the stand-ins.
