# The scheduler of shared memory

`rt/c/pa68vec_sched.c` decides where `VEC` storage lies and what moves when, for the one device that takes it. This is for
whoever changes it.

## The idea

What lies where in shared memory is a matter of time only: the memory is coherent, and a move changes no value. So the
scheduler decides by cost.

It decides from

- the facts of the device and of the host;
- the table of sites, which says what the program does with each generator's storage
  ([Vector generators and the table of sites](../native/domains.md#vector-generators-and-the-table-of-sites));
- what it has seen in this run.

`PA68_VEC_TUNE=plan=driver` turns it off: the driver alone moves things, and every computation is launched whole.

## Its rules for itself

- It has no thread, and one lock.
- The lock is never held across a wait, a collection or compiled code.
- The collector's lock is taken before the scheduler's, never behind it. A thread that asks the collector while it holds
  the scheduler's lock ends the program at once, so every run checks the order.
- All its tables lie in C memory, and grow by doubling.

## What it knows

### The belief

For every granule it keeps where it believes the granule lies: at home, on the device, or on both as a read copy.

Where the backend can tell (`where`), the belief is refreshed before each plan. A granule with a move still queued keeps
its belief. Otherwise an answer from before the move would undo it.

### Units

A unit is one block: of a vector generator, a result, or a block on the host whose site is still being learned. It lives
until the collector frees the block.

The value of a sum is the exception: the program never holds it.

### Per granule

- the pins of the computations that use it now;
- the live units on it;
- the last move queued for it;
- the advice in force.

### Candidates to leave the device

Every unit with a granule on the device is in a list, or in the working set of a computation. The lists are ordered by
last use, and separate

- sites whose consumers come round in a loop from others;
- values from names;
- what a device never used from what it did.

### What a plan costs

A plan touches the units of its computation, the candidates it takes, and their granules, nothing else. Finding a unit
costs the logarithm of their number.

`tests/tools/schedscale-check.py` holds that, by the scheduler's own count of its work and by the instructions that it
adds to an operation.

## Placement

At every allocation of a vector generator, the first rule that applies:

| Case | Where |
|---|---|
| the block is smaller than `min_shared` | the host |
| the table says that only the host uses it | the host |
| the table says that the library offers it | shared memory, unless even the whole block would not pay |
| the table says nothing, and a block of the site was offered in this run | shared memory |
| the table says nothing, and blocks of the site were freed and none was offered | the host |
| otherwise | shared memory |

A block on the host that is offered later sends the next ones of its site to shared memory again.

## The plan before a computation

The *working set* is the granules of the operands and of the result.

1. The units of the working set are asked where they lie.
2. If it does not fit beside what other computations have pinned, the host does the work.
3. If there is not enough room, room is made.
4. What is not on the device moves there by a prefetch.
5. The working set is pinned.

Wherever the host does the work, also because the model says so, its operands come home first, by prefetches.

### The pages of a result

Granules that the result covers whole, in a block that was used before, go to the device
[without their contents](backends.md#pages-without-their-contents) where its record allows that.

The others are moved: the first and the last, which other rows may share, and all of them where an operand lies there
too.

Such a request is work that the device has queued. A result whose launch is refused behind it is kept as one that was
[given up](offer.md#work-that-was-given-up).

### Making room

In this order, and only while room is lacking:

1. Granules that no live unit lies on go home.
2. A collection, where the domain has taken at least the missing bytes since the last one.
3. Candidates go home, in the order of the lists.

A pinned granule never goes home.

### Read copies

A granule goes to the device as a copy only where the unit is advised so, the advice is in force there, and the
computation does not write it.

So the belief never says "copy" where the device holds the granule alone.

## Behind a computation

- Its pins go.
- What it wrote lies on the device alone.
- A result below `return` comes home.
- A name that the host uses between computations comes home by the return rule.
- A value that both sides read is advised read-mostly. The advice ends with the unit, or when its copies are dropped.

### The return rule

It sends home what the host will probably take, so that the host need not fault it home.

- What the host took in the last two passes goes home. A host that takes other granules at every pass gets nothing.
- If that is more than half of the unit, the whole unit goes.
- Where nothing is known yet, a small unit (`RETURN_FIRST`) goes home whole once. A larger one waits for the host's
  faults to teach the rule.

### Probing

A granule sent home is found there by the host, so its use is no longer seen. The rule therefore leaves the unit on the
device now and then (`return-probe` in the log), and keeps what the host then takes.

The distance between probes doubles with every probe that the host answered, up to `PROBE_CAP` returns. Without that
bound, a host that stopped writing would be noticed very late.

### Whether a return pays

The prefetches must cost less than the faults they spare, by the device's facts. A device whose host faults cost next to
nothing gets no returns (`return-dear`).

## A computation beyond the budget

### Pieces

It is cut where two pieces fit beside each other:

| Computation | A piece |
|---|---|
| a map | a range of elements |
| a sum | a node of `PARALLEL`'s tree |

The layer adds the nodes in the tree's order with the library's checks. So the bits are the whole's.

### Two at a time

The next piece is planned and launched before the present one is waited for.

### The kept part

The first granules of the working set stay on the device, as many as the budget holds beside two pieces and what these
take of the device's own memory.

The rest go home behind their launch. A computation that comes round again finds the kept part there.

The bound is one of granules: a piece across it keeps those below.

### The size of a piece

`PA68_VEC_TUNE=piece=BYTES`, or else a share of the budget, and never less than a computation needs. A larger piece
leaves less to keep. A smaller one pays for a plan and a launch more often.

### Where nothing can be cut

If no two pieces fit, the host does the work.

### A piece that goes wrong

- One refused at its buffers, a copy or its launch gives back what it holds.
- One that does not end sets the device aside. The other piece in flight never begins, and the host does the whole.

The rules behind a computation run once, behind the whole.

## The buffers of loops

A loop that runs [by copies](bodies.md#loops-by-copies) has buffers in the device's own memory. Its plan has no granules,
and asks for that many bytes of the budget (`own=` in the log).

Granules go home to make room for them, as for a computation in place. From there to the end of the launch every plan
finds so much less room.

Every launch in shared memory asks so for what it takes beside its granules: the record and the marks of a loop, the
scratch of a sum, the copy of an operand that lies on the heap.

### What the driver has given

A backend asks before it takes memory of its driver, and tells what it gives back (`own dev=` in the log). It is given no
byte beyond the budget, with the granules counted that are believed on the device.

What a driver keeps there of freed or moved rows, unasked, is not in that count.

A backend [keeps](backends.md#the-pool) what launches used, for later ones. Where a plan lacks room, it is asked to give
that back first, which it can where nothing runs.

## A freed block

It gives back every granule that lies wholly inside its storage (`pa68_gc_block_storage`), with the header and the
slack, to the belief and to the device alike.

Where a device's discard moves no page, as CUDA's, the belief stays: the next result in that block finds its granules
where they lie.

By its elements alone, the granules at both ends of every freed row would stay.

## A lost device

### What was lost

The backend is asked first. Then the belief is: each unit is asked once more where it lies, if anybody can tell. A live
unit with a granule on the device alone ends the program.

Where nobody can tell, a granule on its way home counts as on the device, until its move was seen to end.

A block that [the layer alone keeps](offer.md#work-that-was-given-up) is not live here.

Where nothing was lost, everything that was believed on the device lies at home from there on (`lost-home` in the log).
Another device may take it.

With `plan=driver` there is no belief, and everything on the device counts as lost.

### A move that meets the loss

It ends the work it belongs to: the plan, the rules behind a computation, or the host's work. No later move can succeed,
and the layer meets the loss behind it.

### An allocation beside a loss

A block goes where the layer chose before the loss. `PA68_VEC_TUNE=place_wait=MICROSECONDS` widens that moment, for a
test.

## The log

### What it has

`PA68_VEC_VERBOSE=2` writes every event and decision with its inputs, a line each. The simulated device writes its own
lines there: what it answered, the advice it took, what a loss took.

### Whole lines

Every line is written by one write. An end that the runtime makes on purpose writes a last line, `log-end`, and nothing
comes behind it.

It says how many tasks were still running (`running=`), for a program may end beside a future that nobody awaits.

- That end waits a second at most for a line in progress.
- A line is written under the scheduler's lock. Where the log is a pipe that nobody reads, the program waits there.
- A kill, or a panic of the system layer, may cut the last line.
- On the standard error, lines of the collector may come between. `PA68_VEC_LOG=FILE` has whole lines only.

#### A loop without its last line

An input of a session may fail while its loop is waited for. The loop has no line `turn` then; `left` says how many are
no longer counted on the host.

## The judge of the log

`tests/tools/sched-check.py` makes every decision again from the inputs in the log, and fails where the log decides
otherwise, in either direction.

### What it holds

- the placements, the plans, the returns, the pieces and the divisions;
- the memory of the device's own in the budget, and the rows that come home before they are copied.

### What it holds of loops

- Which devices are asked for one, and the way that each takes it.
- Its time there with the copies and the moves, the device's load, and the device chosen.
- When a turn began and ended, against the choices around it, how many loops shared the pool, and what was taken off.
- Which texts are built, for which price, which are `ready` before the choice, and where the next result is made.
- That the next device is asked where nothing was launched, and none that was set aside.
- That no part of a divided loop is launched before all have their memory, and that a loop is divided anew only where a
  device refused.

### What it holds of the log itself

- the working set, named alike in the lines before and behind a computation;
- the belief, against the simulated device's own answers, at a loss and where a plan found no room;
- that every computation cut into pieces is finished, and that the log ends with its last line.

### What it takes on trust

The collector's answer whether a block is live, the times measured, and the compiler's count of a body's operations.

A driver's own word too: that it did not take a loop's text, or had no memory for a part (`refuse` in the log).

#### Of a turn by the real clock

It cannot tell

- whether a launch took as long as the backend says, and what a part of a division did beside the others;
- how long the build of a text took, but that the time before the launch holds it;
- how long the creator stood for a collection, and how much an iteration that came back took;
- what the first iterations took, and whether their thread had just waited for a launch.

`clock=sim` has all of these exact.
