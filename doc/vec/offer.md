# The offer of whole-row work, and co-execution

For whoever changes how a computation reaches a device. Use is described in [Vector storage and devices](../vec.md).

The layer of devices is `rt/c/pa68vec.c`, with its interface in `pa68vec.h`.

## How devices are attached

### The thread

A program with vector generators, or with an entry for a loop's body, starts a thread of the layer. It attaches the
devices while the program runs, and touches neither the collector nor the pool.

The first vector generator that finds the devices attached *adopts* them: it sets their budgets and makes a domain of
the collector for each device's shared memory.

### Facts and their states

A device's record is a list of facts (`rt/c/pa68vecrec.c`), each in one state:

| State | Meaning |
|---|---|
| asked | announced by the library |
| verified | found by trying |
| measured | found by timing |
| given | by the user, with `pa68devices --set` |
| absent | nothing is known |

A capability counts only where it is verified. A rate, a granule and the bound on a launch's time count in any state.

So a device that announces what it does not do is found out. Where `state.verification` is not `passed`, no kind of
memory counts, and the device does nothing, integers included.

### Facts given by hand

What is given for a capability, or for a size of the device's memory, stands beside what was found, and the smaller of
the two counts (`pa_vec_least`). The report names each, and says whether it is used.

A key that nothing asks for is not given, nor one that says of what the facts are (`pa_vec_giveable`).

### The facts of a record

`pa_vec_keys` in `rt/c/pa68vecrec.c` is the list. `pa68devices` writes them.

| Group | Facts |
|---|---|
| identity | `name`, `vendor`, `kind`, `uuid`, `pci`, the versions of the driver, the backend and PA/68 |
| code | `code.ptx`, `code.sm`, `code.opencl_c`, `code.spirv`; `none` where the driver [did not take a text](backends.md#what-a-wrong-result-means) of the verification |
| formats | `binary32.denormals`, `.round`, `.div`, `.sqrt`, `.contract`; `binary64`, `binary64.sqrt`, `int128`, `fp8`, `fp4` |
| memory | `memory.total`, `.free`, `.largest`, `.kinds`, `.unified`, `.align`; `shared.zero` |
| limits, state | `limits.compute_units` and its kin; `limits.launch_time`, [the longest launch](backends.md#a-system-that-ends-long-kernels); whether the device is set aside, and why |

### The facts of time

| Facts | What takes the time |
|---|---|
| `rate.launch_lat` | a launch |
| `rate.copy_in_bw`, `rate.copy_out_bw` | a copy to the device, and home |
| `rate.device_bw`, `rate.binary64`, `rate.binary32`, `rate.int64`, `rate.conversion` | the work, by memory and by operation |
| `shared.move_lat`, `shared.move_in_bw`, `shared.move_out_bw` | a move by prefetch |
| `shared.fresh_bw` | a move by prefetch of pages that nobody has touched |
| `shared.renew_lat`, `shared.renew_bw` | [pages taken without their contents](backends.md#pages-without-their-contents), where `shared.renew` is `yes` |
| `shared.fault_lat`, `shared.fault_in_bw`, `shared.fault_out_bw` | a move by faults |
| `shared.mapped_bw`, `shared.dup_invalidate`, `shared.thrash_bw` | a read of what lies on the host, a write to a read copy, a full device |

`shared.granule` is the unit of a move. `shared.min_shared` is the smallest block worth placing.

### The facts of the host

The rates of the processor are lists: `rate.binary64_at`, `rate.int64_at`, `rate.conversion_at`, `rate.tree_at` and
`rate.help_at`, at 1, 2, 4, ... threads, the last at `limits.compute_units`.

### The files of facts

- A file is taken only where it is a regular file, and the driver's, the backend's and PA/68's versions in it are the
  present ones.
- It is written under a temporary name first, so that no program reads half a record.
- What was given by hand in a file that is not taken goes into the new one (`pa_vec_read_given`), but for the rates. So it
  does from a file that is cut off or of another format.
- Nothing is taken over from another device's file.

### The verification

Where there is no file, the layer runs `pa68devices --measure ITEM --uuid UUID` as a child and reads the record from its
output.

- A child that has not ended at the limit is killed, and the device is set aside. So is one whose verification fails.
- The child never outlives the program: it ends with the thread that started it, and by itself at its limit.

### At the end of the program

A verification that still runs is ended. The report waits for the devices no longer than the limit.

## Where a block of `VEC` storage goes

It lies in the shared memory of [one device](#the-device-that-takes-it), where all of these hold:

- the block has no pointer in it;
- the program collects, that is, it is compiled natively;
- the block has at least `min_shared` bytes;
- the compiler found a part of the elements to place;
- [the scheduler](scheduler.md#placement) says so.

Every other block lies in the heap's arenas, in the domain for `VEC` storage of the host.

### The device that takes it

It is the same for all blocks, because a computation in place needs all its rows in one shared memory. Of the devices
that have a domain it is

1. one that computes reals exactly, where there is such a device;
2. of these the one that reads its own memory fastest;
3. of equal ones the first in the list.

When that device is set aside, the next one by these rules takes over. What lies in the first one's memory stays there,
and comes home where it is used.

### When a device has a domain

Its shared memory is verified, it does not work on the host's own memory, the list does not ask for copies, and its
budget is not 0.

### A budget and the collector

The budget is the allowance of the device's domain
([The collector's domains](../native/domains.md#the-collectors-domains)). When the program has taken that much since the
last collection, one comes.

## The offer of whole-row work

### In the library

The operations of `ROWS`, and `sum_real` and `sum_int` of `PARALLEL`, go through three steps:

1. The hole `pa68_vec_ready` asks whether a device is ready: a load of the layer's word and a test of the row's length.
2. A hole `vec offer ...` of the prelude offers the computation.
3. Where the offer yields a row without elements, the library does the work itself.

The hole of the first step takes the length, so that it is a call that stands in place. A parameterless routine would be
called.

### Routines of their own

The offer and what follows a declined one stand in routines beside the operation (`offered_real_rows`,
`offered_sum_real`). The prologue sets up every row a routine declares, reached or not, and short operations would pay
for that.

### What must hold

`pa_x_vec_offer` gives a computation to a device only where

- an operand lies in `VEC` storage;
- no C function that may wait runs beside the program;
- a device does it exactly, by what its verification found;
- the device reaches the operands;
- they fit its budget, or [can be cut into pieces](scheduler.md#a-computation-beyond-the-budget) that do;
- `offload` allows it.

### Which facts mean "exactly"

| Operation | Facts |
|---|---|
| on reals | `binary64 = native` |
| on short reals | also `binary32.denormals = yes`, and for a quotient `binary32.div = correct` |
| on integers | none |

What a device only announces is not leaned on.

### Which model decides

The device's time is made of its latency, the moves or copies of what does not lie there, the work at its rate, and the
return of the result.

Times `margin`, it must be less than the host's time for the same work.

Where a rate that the model needs is not known, nothing is offered, and the report counts it.

### The host's rates

They come from the first of these that there is:

1. the `[host]` section of a record file;
2. `host.record`, where it names this processor and this version, and has every rate once, measured and in range.

Otherwise `pa68devices --measure host` makes the file in a child that may outlive the program. It is not started where
the control group's memory limit leaves no room.

Where a device's system ends long kernels, the record is read or made whatever `offload` says.

### How the host is measured

Every rate is the best of several passes over all of them, within about a second. What runs beside a measurement only
ever makes a rate lower and a cost higher.

The two costs of [co-execution](#the-model) are formed within a round, from runs one behind the other.

A division's own cost is that of the hand-over between two threads, not of the memory. So it is taken on short rows. It is
at least the time of the launch.

### A record that is not kept

A steady load shows in no figure. So the tool reads from the system how many processors other programs kept busy
meanwhile. The program that waits for the rates is one of them.

Above the bound, the record goes to `host.preliminary`. A child that a program starts answers from there while it holds:
a minute at first, and longer behind each further attempt.

Each attempt keeps the best figures of all before it. `tests/native/hostfacts_test.c` holds all this on a planted clock.

### At a number of threads

The rate used is that for the pool's number of workers, between two measured numbers on the line between them.

The first offer of a program whose pool has not started yet finds no idle worker.

### While the device works

The thread that offers leaves the active workers (`pa_x_wait_begin`), so that a collection can go on. The layer holds
the operands and the result in a root of its own.

Under `PA68_GC=stress` it collects wherever it holds something. A reference in no root is then lost in the tests.

## When something goes wrong

| What happens | The device | What the program sees |
|---|---|---|
| an element that the device would not give: a NaN, a value a check refuses | stays | what the library's text does, which then does the work |
| memory is refused | stays | nothing |
| a launch or a copy fails | is set aside | nothing |
| a launch does not end within `launch_limit`, or [does not begin](#a-launch-that-does-not-begin) | is set aside | nothing |
| the device was set aside while the launch waited behind another | | nothing |
| the device is lost | is set aside | the failure, where the only copy of a value still in use may have been there; otherwise nothing |

Where every device is set aside, `VEC` is `HEAP` again.

### The limit of a launch

It counts from when the device begins the launch, not the work queued before it.

#### A launch that does not begin

Whoever waits for a launch bounds it. Something else may stand before it that nobody waits for: a kernel that the driver
had taken when it refused the rest of its launch, or a copy.

So the device has `launch_limit` to go on: a launch begins or ends there, or a copy to it or a move has ended. Much
work, each piece of it shorter than the limit, is waited for.

A device that stands still for so long is set aside.

A call of the driver's that never returns has no limit: the program stands with it.

#### Moves home that do not end

A result that the host wants goes home by a move, and the host waits for it by the same rule.

Where such moves stand still, the device is set aside. No other move home is waited for there, so the limit is paid once.

### Work that was given up

The device may still run what was queued. The launch's record, the device's buffers and the blocks it reads and writes
are kept until the device has ended them, or until the program ends.

So it is where the driver refuses a call behind a kernel it had taken, and where another task's call finds the device
lost: what was queued before may still run.

#### When it is given back

What the device has ended is given back when a computation is offered, and behind every collection. A device that stands
still meanwhile for `launch_limit` is set aside there.

A device that has a thousand such launches takes no other until it has ended some. So what they hold has a bound.

Meanwhile the processor computes. With `offload=always` whoever offers a computation waits for the device instead,
`launch_limit` at most.

#### What it is

What the layer alone keeps for such work is no value of the program's any more. A device that is lost with it ends
nothing.

### A loss that any call told

A driver tells of a loss at the next call, whatever that is. The backend notes it (its entry `gone`).

The layer looks where a computation ends, and where an operation or a loop leaves it.

So the loss is met before the host computes from rows that lay there, also where the call wanted memory and got none.

Where rows were moved and the host is to do the work, the driver is asked once more.

### A loss that the host meets first

The host may touch storage that a lost device held. The runtime's handler for faults asks the layer, and the program
ends in the same way.

## Collections

- At an offer, a device's domain that holds more than its budget asks for a collection where it has taken at least the
  excess since the last one. A collection gives back at most what was taken since.
- Behind every collection the layer tells the device which blocks were freed. Their contents need not be moved.

## Calls of C functions

Storage may lie on a device whose memory the system cannot reach. Native code asks the word `pa_vec_away` before a C
call, and where it is not 0 everything comes home first. Only the simulated device needs this.

`pa_x_block_begin` asks it too, before a call that may wait.

### The runtime's own transput

It must never give the system storage of the program. It copies into buffers of its own, and a fault there brings a
granule home. So nothing but C calls has to ask.

## Co-execution

One computation can be divided between a device and the processor.

### When it is weighed

The model has chosen a device for a computation, and

- the computation fits the budget, so that it is not cut into pieces;
- the device is the scheduler's, or works on the host's memory.

### Who does what

| Computation | The device | The host |
|---|---|---|
| a map of n elements | the elements below the cut | the rest |
| a sum | the nodes of the tree left of the cut | the other nodes |

The host's part is done by the thread that offers and by workers of the pool that are idle or looking for a task.

### Where the cut can be

- For a map, at an element where a granule of every operand and of the result begins. If there is no such place, the map
  is not divided. Otherwise a granule that both sides use would move under both.
- For a sum, at the boundary of a node of `PARALLEL`'s tree.

So the bits are those of the whole, wherever the cut is.

### The model

Each side has a fixed cost and a cost an element. The host's part also pays for moving home what of it lies on the
device.

The cut makes both sides end together. The computation is divided where that end, with the division's own cost, comes
before the faster side alone would be done.

| Term | Fact of the record |
|---|---|
| calling the helpers | `rate.help_at` |
| the division itself | `rate.split_lat` |

### What a run teaches

Each class of computations keeps two corrections: how long each side took against what the model said, in its last
division. They scale the next decision, within bounds.

A decision not to divide moves them part of the way back to 1. Otherwise one division slowed by chance would keep a
class undivided for the rest of the run.

### The order of events

1. What of the host's part lies on the device comes home.
2. The device's part is planned and launched.
3. The pool's helped computation is claimed, and the host's part runs.
4. The helpers are let go.
5. The thread waits for the device.
6. The scheduler's rules run, as behind a whole computation.

Between the claim and the end of the host's part nothing waits, collects or jumps. `tests/tools/claims-check.py` reads
that from the source, because no program can show it.

### A failure in one part

An element that either side would not give ends the whole computation. The library's text then does it, and fails at its
own least index.

### What is not divided

- a computation cut into pieces;
- one on a device with memory of its own.

While another helped computation runs, the host's part is the calling thread's alone.

## The pool's helped computation

`rt/c/pa68par.c` has one routine for work in slabs that idle workers help with. The long copy is its other client.

| Routine | What it does |
|---|---|
| `pa_x_help_claim` | makes the caller's computation the one helped, and yields how many workers could come |
| `pa_x_help_run` | calls workers; the caller and those that come take slabs by a counter |
| `pa_x_help_drop` | ends the claim |

### What it keeps to

- The caller never waits for a worker that has not come: such a call is revoked.
- The caller does not park while a helper works, so no collection starts meanwhile.
- A slab whose work refuses ends the taking.
- Helpers run no compiled code, and touch only their ranges.

### Workers that look for a task

Such a worker may be called too. It leaves the count of searching workers first, and where a new task relied on it,
another worker is woken.
