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
| [the simulated device](simulated.md) | `rt/c/pa68vec_sim.c` |

### Rules for all of them

- A driver's library is loaded only where the list names it. Nothing else of a vendor is needed: no header, no compiler.
- No kernel runs when a device is attached. The kernels run first in `pa68devices`, in a child with a time limit.
- Nothing waits for a device where the layer must not wait.
- No launch is given an address outside the blocks that the driver handed out.
- At the end of the program, what the process holds goes with it. A release would wait for the queue.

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

One routine serves every real backend, through the backend's own entries. So what is verified is what the layer will
use.

### What it tries

- copies there and back;
- every operation over every class of values, against the host's kernels, bit for bit;
- the tree at lengths around every boundary of its nodes, with values of unlike magnitude, where another tree gives
  other bits;
- the flag, by one case for each reason;
- short reals: a quotient, a product below the normal range, and a product followed by a sum;
- for CUDA, managed memory.

### What it measures

The latency of a launch, the copies, the bandwidth of the device, its rates, and for shared memory the moves and faults
both ways.

### The version

A backend's version names a hash of its kernels. Facts that were verified with other kernels are not taken.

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

The wait polls the last read's event, then reads the status of every command of the launch. OpenCL leaves open what
follows a command that failed.

### Releasing buffers

NVIDIA's release of a buffer waits for every kernel of the context. So buffers no longer needed wait in a list until all
kernels, copies and reads queued have been seen to end.

### Threads

Setting the arguments of a kernel and queueing it are held together by a lock. OpenCL's kernels are not safe between
threads.

### The text of a body

NVIDIA's `clBuildProgram` waits for every kernel of the context. The backend looks first until nothing runs. A launch that
another thread queues between the look and the build is still waited for.

### What the driver answers

| Answer | Outcome |
|---|---|
| success | the result is the program's |
| `-4`, `-5`, `-6`, `-61` | memory refused; the device stays |
| any other error | the device is set aside; nothing is lost, for the host holds every value |

## The CUDA backend

### Attaching

`libcuda.so.1` is the driver's own library. The backend needs that of CUDA 9.2 or later.

Each entry is taken by its newest known name, or else by an older one. A driver that lacks an entry the backend needs
gives no device, and the report says which entry.

The backend retains the device's primary context, makes two streams, and has the driver take the PTX.

Every entry runs between `cuCtxPushCurrent` and `cuCtxPopCurrent`. So a program's own use of CUDA through `NEST C` finds
its context as it left it.

### Managed memory

Where it is verified, the device's domain of the collector takes its arenas from `cuMemAllocManaged`, and `VEC` storage
lies there.

The driver moves pages under faults of the host and under system calls. So nothing is protected, and nothing comes home
before a C call.

`cuda:copies`, and every program compiled through C, use the device's own memory with copies.

### The host's own pages

Some drivers let a device reach them. The backend never does: kernels over such pages have brought drivers to a halt.

### Clearing

The collector's clearing is done by the host, and a freed block is not discarded. It is handed out again first, and a
discarded page costs a fresh fault on either side.

### Launches

- The copies have a stream of their own, which a launch waits for by an event.
- The flag is a word of pinned memory that the kernels write.
- The marks lie in the device's own memory: an atomic operation on the host's is not one for the host.
- What a computation has moved home for the host goes by the copies' stream, where no kernel stands before it. The host
  waits for these moves alone.
- An event before the kernels and one behind them say when a launch began and ended.

### The text of a body

The driver's compiler makes an image of the PTX (`cuLinkCreate` and the entries beside it), and waits for nothing that
runs. The image is loaded as a module.

A load waits for every kernel of the context, and so does an allocation of another thread beside it. So the backend loads
under the lock of the queue, where both streams are idle.

An image that could not be loaded is kept for the next launch.

### Releasing memory

A free waits for every kernel that runs. So memory is given back only when both streams have been seen idle, at the next
launch or allocation, under the lock of the queue.

### What the driver answers

| Answer | Outcome |
|---|---|
| `CUDA_ERROR_OUT_OF_MEMORY` | memory refused; the device stays |
| `CUDA_ERROR_ECC_UNCORRECTABLE`, `CUDA_ERROR_DEVICE_UNAVAILABLE` | the device is lost |
| any other | the device is set aside; managed memory outlives the context, so nothing is lost |

At a loss, every block still in use in the managed memory counts as lost. Nobody can say what lay where.

### Why there is no `where` and no `advise`

The scheduler would like to ask where a page lies. The driver does not tell:

- it gives the advice in force and the target of the last prefetch, not the place;
- the host's page table answers only where no advice was ever given;
- under read-mostly advice a granule can be split between the sides;
- an answer read while a move is queued is soon wrong.

So the scheduler keeps its own belief there. An entry that answers must first be tried under advice, with a queued move,
and with a granule that is split.

## Drivers for the tests

`tests/native/fakeocl.c` and `tests/native/fakecuda.c` are stand-ins for the drivers' libraries, found first through
`LD_LIBRARY_PATH`. So the use of a driver is tested on every machine, and no check opens a real driver by accident.

### What they do

- They compute each kernel by a model of it, and wait where a real driver waits.
- They compute a body from its text. For PTX that is an interpreter, `tests/native/ptxrun.h`.
- They abort with `STRICT` where a kernel, a copy or a prefetch is given an address that they did not hand out.
- They abort where a buffer is released too early, or a context is not given back.
- They abort where a body reads or writes outside the captures, the rows these describe, the launch's part of the result,
  the flag and the marks.
- They abort where a launch is given marks that hold those of another.
- The CUDA stand-in aborts where a body is loaded while something runs.

### What can be asked of them

`PA68_FAKE_DRIVER` makes them do what real drivers do now and then: no device, no binary64, refused memory, a kernel
that fails or never ends, wrong arithmetic, a lost device.

They can also run a loop's body over few work-items, so that each has many iterations.

Without the pragma, the option or the `.rn` forms, they fuse and approximate as NVIDIA's compilers do.

### Managed memory

The CUDA stand-in maps it twice, as the program sees it and as the device does. `tests/native/fakecuda_test.c` holds it,
step by step, to what a real device does. The head of the file says where it differs.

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
