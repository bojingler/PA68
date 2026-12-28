# Where a loop runs

How the layer decides between the host and the devices for the rest of a `DPAR FOR` loop with an
[entry](bodies.md#the-entry), and what it learns from the turns of the loop. For whoever changes that.

The arithmetic is two files without a clock and without a device: `rt/c/pa68vec_learn.h` and `rt/c/pa68par_look.h`. The
rest is in `rt/c/pa68vec.c`, under one lock (`load_mu`).

With `offload=always` nothing of this is asked, and nothing is learnt.

## The forecast

### The first iterations

The creator of a loop computes them and measures what one takes, batch by batch.

For a loop that a device may take, one dear moment must not make the average: a fresh page of the result, or a processor that
was lost for a while.

So the creator goes on until the batches without the dearest one took half of `PA68_MEASURE_NS`. The average is theirs.

Other loops, and all loops where no device is attached, are measured as always.

#### The bounds

They hold whatever the body does:

- the batches behind the end that any loop has take less than half of `PA68_MEASURE_NS` together, but for the last one;
- there are at most `PA_LOOK_MORE` of them;
- the first batch of these has a single iteration, and a batch never more than double the one before.

So where every iteration is dearer than all before it, just one more is computed before the offer.

With `PA68_MEASURE_NS=1`, which most tests set, a loop is offered behind its first iteration.

#### Behind a wait for a device

A thread that has slept long at a stretch may compute more slowly for a while, longer than anything that could be computed and
thrown away. The host would look dearer just where the device has the loop.

The short sleeps of [a wait for a launch](backends.md#waiting-for-a-launch) spare most threads that; a simulated device's one
long sleep does not.

So a loop keeps what its first iterations took the last two times without such a wait before them. Behind one the lesser of these
counts, if it is less.

### On the host

The iterations by what one takes, shared among the workers, and shared once more among the loops that the pool computes at
that moment.

Rows that lie on a device come home first. That is no part of the forecast, and is added to it.

### On a device

The launch, and the iterations at the device's rates by the operations that the compiler counted in one pass through the
body. An inner loop counts once, however often it turns.

What stands before the launch is no part of this forecast, and is added to it: the device's [load](#the-load), the copies, and
the moves of the rows.

#### The way home

A row of `VEC` storage that the program's own code reads comes home behind the loop, one day. The compiler's record of the
generator says whether it does ([where storage lies](scheduler.md)).

So where such a row would have to move in now, its way home is added too. A row that lies on the device already is not charged
again, and no result is.

#### A body with a loop of its own

There the count alone says little. The model scales it by a measurement: the host has done the first iterations, and
knows its own rates (`host.record`).

An iteration that took the host a thousand passes takes the device a thousand passes. Iterations that are unlike the
first ones are foreseen wrongly.

Where the host's rates are not known, nominal ones stand for them. A device whose system
[ends long kernels](backends.md#a-system-that-ends-long-kernels) then gets no such loop.

#### Few and long iterations

A device is fast because it computes many iterations at a time. A single one takes it no less than it takes a processor.

So in the model the iterations of a loop never take a device less than one of them took the host's thread.

## What a loop has learnt

### A turn

A turn on a device is the time from the offer of the rest to the end of the loop's join. It is the creator's clock, which stands
during a collection.

So everything is in it that the loop costs there: iterations that came back, all of them perhaps, the way home of their granules,
and what the host made of them.

A turn on the host begins with the choice.

#### What is taken off

What stood before the launch: the wait behind other launches and the build of a text as they were, the moves as they were
foreseen. At least a sixteenth of the turn is left.

A turn that failed, was cancelled, lost its device or was given up teaches nothing.

### The factor

It is what the turn took over what was foreseen. What counts is the mean of the side's last twelve, with the dearest of them taken
for the one next to it.

So one delay changes no choice, and a side that is dear every second, third or fourth turn has its average.

#### What bounds the mean

- It is no less than the least of the last three factors. So a side that has changed for good is seen at the third turn.
- It is no less than half the lesser of the last two. So one that has changed by much is seen at the second.
- Of two turns the lesser counts, of a single one the lesser of it and the first factor. So a side that disappoints is taken a
  second time, and then no more.
- A try that is better by `PA_LEARN_KEEP` begins the twelve anew, so an improvement counts at once.

### For whom

A factor belongs to a loop with the routines it was handed, to a size, and to a *side*. A size is a power of four of the
number of iterations.

The sides are the host, and every device by each of its two [ways](bodies.md#the-way-to-the-rows).

One loop teaches nothing about another.

#### The first factor

A side that has none at a size begins with the first of these that is there, and never below 1:

1. its own factor at the nearest size;
2. what the loop learnt last there under another list of routines;
3. for a device, the least factor that any other side of a device has learnt for this loop. A count of operations that is
   wrong is wrong on every device.

## The choice

A side takes what stands before it and its factor times its forecast.

| Which sides have a factor at this size | The device has the loop where |
|---|---|
| not both | it is `margin` times faster |
| both | it is faster by `PA_LEARN_KEEP`. If it had the loop last, the host has to be faster by that |

`margin` weighs the host's forecast, so it moves the second rule as well.

The device that had the loop last keeps it against other devices too, and against its own other way: they have to be faster by
`PA_LEARN_KEEP`.

Of equal devices the one with the faster rates has the loop, then the first of the list.

The choice and the new load are one step under the lock. So two tasks that choose at once take two devices, or one of them
the host.

### The load

It is the greater of two figures:

- the sum of what was expected for everything in flight on the device, the library's operations too;
- the time since a launch was last seen to end on the device, while something is in flight there.

The second keeps loops away from a launch that hangs, long before `launch_limit` sets the device aside. What stays on
the host, a refusal and a wait given up are no signs of its life.

A figure is taken off by the task that added it, when it stops waiting for its launch.

### A loop divided

Where two devices or more take a loop by copies, [dividing it](bodies.md#a-loop-divided) is one side more.

The parts are cut by the factors that the devices have with a part. Such a factor begins with the device's own, and what devices
take beside each other says nothing of one alone.

A factor holds for a launch and its iterations, not for the copies.

#### Its forecast

The shares are worked out with the devices' loads and without them. What the loads add stands before
the launch, like a load. Behind the turn, what the parts have waited takes its place.

Against a device that reads the rows in place a division counts only where it is shorter than that device without the rows'
way there. A division copies them at every turn.

#### What a divided turn teaches

- Every device learns from the time of its own part, if no iteration came back. What came back belongs to the loop, and to no
  device.
- The division has a factor of its own, for what the parts do not explain. It begins again at 1 when other devices would share the
  loop, or when the parts' factors have changed the forecast by more than `PA_LEARN_KEEP`.

While the division is tried no device is tried by copies, for the division has them. Their own accounts go on.

#### The texts

A device whose text is not built yet has its part only when that build is paid for.

The gain is the one over the best side that needs no build, mostly a single device. One text is built at a time, but for a
[try](#a-side-that-is-tried-again), which builds all that it needs.

### A text that is not built yet

A driver turns a loop's text into a program once for every device, and that may take longer than many turns of the loop.

So a device without the program gets the loop only when the build is paid for: by what this turn would gain, and by what the
earlier ones have lost for want of it.

As long as it is not, the choice is made without that device.

The gain is the one over the best side that needs no build. What is lost is kept for each device by itself, and is forgotten
when a program is built for any of them.

The result's row lies meanwhile where that device would have the loop in place.

#### What a build costs

It grows with the length of the text: at first by `PA_LEARN_BUILD_START`, or by `rate.build` of the device's record. Later the
mean of what the device's last two builds took over that corrects it.

A text that the driver refuses says nothing of what one costs.

A simulated device builds for nothing, unless its record says otherwise. Under `offload=always` a text is built at the first
launch.

### A side that is tried again

A loop may change, or a turn may have come at a bad moment. So a side that its factor alone keeps out is *tried* again.

It is due when the loss expected of one turn there is a thirty-second of the loop's own time on its *account*.

#### The account

It begins when the side loses the loop, and anew with every try. For a side that never had the loop it begins with the loop's
first turn at that size.

#### The loss

It is what a turn there is expected to take longer than on the side that has the loop, with the way of the rows there and back,
and the builds of the texts that are missing.

At least a quarter of a turn counts.

#### Which sides are tried

- A device, only where the forecast itself, without a factor, puts it before the side that has the loop, by the margin of a side
  that has no factor.
- The host, always. Its forecast comes from the first iterations, and these may say too much. Where it is far slower its account
  is practically never due.

## Several tasks in one loop

They share what the loop has learnt.

One task at a time tries a side, and the others go on where the loop is.

The try sets the side's account far ahead, and the end of its turn sets it right. So a try that fails, and never tells, is
made again later.

Other loops may join a turn on the host, or leave it. The end of the turn counts how many there were on average, so the factor
is that of the loop alone.

Tasks that are no loops are not seen.

## Where the next result is made

The row of the result is made before the loop runs, so the turn before decides
([`pa_x_vec_new_row_d`](bodies.md#the-start-of-a-loop)). It lies in the shared memory of the device that
[takes `VEC` storage](offer.md#where-a-block-of-vec-storage-goes) where

- that device has the loop in place;
- or it would have it, or be tried, had the last result lain there with the rows that the body reads.

A loop's first result at a size is made there too.

Otherwise the row is on the heap, for fresh pages of shared memory would make a loop on the host slower. It is there at once where

- it is smaller than `min_shared`;
- nothing is offloaded;
- a row the body reads lies outside that shared memory.

## Loops at the same place in the table

The table has a fixed number of places, found by the entry, the size and the side. A full table learns nothing new and forgets
nothing: the forecast alone decides then, at its `margin`.

The report says how many loops were noted, for how many the next result is on the heap, and how often a side was tried.

## A clock for the tests

With `PA68_VEC_TUNE=clock=sim` a turn takes what the record of a [simulated device](simulated.md#time) says, on the host too.
Then the number of turns that each side gets is exact.

`tests/tools/sched-check.py` makes every choice again from the log: the factors from the lines `turn`, every side's time, the
side, the tries and the loads. Its rules are written from this page.
