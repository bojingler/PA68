# Tasks

What `DPAR`, `DPAR FOR`, `ASYNC`, `AWAIT` and `PAR` become. The runtime of tasks is `rt/c/pa68par.c`; the emitted code
builds the arguments and calls it. Who runs a task is in [The pool](pool.md).

## `DPAR`

1. `pa_x_group_begin` opens the group.
2. `pa_x_spawn` makes a task for every unit. A thunk of the unit calls its routine with the frame and the arguments of
   the record, and stores the value.
3. `pa_x_group_join` waits until every child has ended or was dropped, and raises the outcome of the failing child with
   the least index.

### A task and its group

A task never unwinds over a group that it has begun and not joined, because the units write into its frame.

If it fails between two spawns, or is cancelled there, the units it has spawned are cancelled and waited for first
(`abandon_open`).

## `DPAR FOR`

`pa_x_dpar_for` cuts the iterations into chunks, and each chunk is a task.

### The body is a routine over a chunk

Its parameters are the control value, what it captured, the first and last iteration, the step, and where the results
go. The loop is inside, so an iteration costs no call.

- `task-index` notes the iteration for the task's path and the choice of the failure.
- `elem-put` stores a value into its element.

The reference interpreter makes a task of every iteration.

### How the chunks are cut

Nothing is known of what an iteration costs. So with more than one worker it is measured:

1. The worker that creates the loop runs the first iterations itself, and looks at the clock between batches. The time
   in which it stood still for a collection does not count.
2. It cuts the rest into chunks that are worth a task.

A loop too short to gain has ended by then, and queues nothing. With one worker the loop is one chunk, unless
[a device](../vec/bodies.md) is there to run bodies.

### An iteration that goes on

The clock is looked at between iterations, so a long one would hold up whatever lies behind it. Therefore the rest of a
chunk is *offered* to others while a part of it runs.

A thread of the pool, which is no worker, looks at the offers now and then. It takes the rest where a part has gone on
for longer than it costs to start another worker, and a worker is hungry:

| The part belongs to | What becomes of the rest |
|---|---|
| the loop's first chunk | the chunks its creator would have cut |
| another chunk | a part for each hungry worker, four at most; each of them offers its own rest in turn |

The chunk ends with the part under way. So the iterations of a loop of a few long ones run side by side from the
beginning, and a short loop has ended before anybody looks.

#### What is not offered

- What lies in the same part as the long iteration: the body's routine has the bounds of the part already. By what the
  iterations before it took, a part is short.
- The rest of a loop that [a device](../vec/bodies.md) may run, while its first chunk is measured. The device is asked
  behind that chunk, and what it leaves to the host is offered like the rest of any chunk.
- A chunk inside eight others on the same worker, as in loops nested so deep. The inner chunks are the smaller pieces.
- Anything while a collection runs. Where one follows another without a pause, the rest may wait for the part.

#### Whose the rest is

The worker says what it offers, and takes it back behind the part. The thread says that it looks, and then what it has
decided. Each writes first and reads second, so one of them sees the other.

- Where the thread comes too late, it takes nothing.
- Where the worker comes while the thread decides, it waits for the decision, which needs no lock that is held for long
  and no collection.

#### What the worker pays

The worker pays plain stores and loads, no lock and no locked instruction: the thread makes the processors agree
(`membarrier`) when it has found something.

A filter of system calls may refuse that later, one that the program or a library of its sets up. Then the thread has
come too late every time, and takes nothing any more.

### A chunk is split

A chunk of a loop that was cut runs in parts, with a look at the clock between two of them. The upper half of what is
left becomes a new chunk where

- this chunk has run as long as a chunk should;
- the rest is worth two chunks, by what the iterations have cost here;
- the loop has no chunk queued, which would be taken first;
- a worker is *hungry*: idle, looking for a task, or asleep at a join.

So iterations that turn out dearer than the first ones do not leave one worker with a long chunk.

#### Who runs the new chunk

It is queued with the worker that created the loop, and the join takes it like the others.

Where nobody has begun it when the chunk it was split from ends, the worker of that chunk
[runs it next](pool.md#the-worker-of-a-chunk-behind-it).

## `ASYNC` and `AWAIT`

`ASYNC` makes a pending task. With more than one worker it is queued, and an idle worker may run it before it is
awaited.

| `AWAIT` of | What happens |
|---|---|
| a future that has ended | its value, or its failure with the note of this `AWAIT` |
| a pending one | the awaiting worker runs it |
| one that runs elsewhere | the worker waits |
| one that nobody gave a computation | `F-undefined-value` at once |
| itself, through what this worker runs | `F-deadlock` |

### A future may outlive its creator

Its body is a routine of the program or the module the clause stands in, not of the routine that makes it. All it
applies from outside are values it holds.

Its scope is the newest among those values. The result is checked against it before it is published: a newer one is the
future's `F-scope`.

The value of a `DPAR` or a `DPAR FOR` is checked where the construct yields.

## Cancellation

Once every child before a failing one has ended, the outcome of the group is fixed. Then

- children behind it that are still queued are dropped;
- those that run are marked, and stop at their next cancellation point.

So a long child behind the failing one does not delay the outcome.

### What is cancelled

Whatever lies below a marked child: its children, their groups, and the futures it created with what those run. A handle
made there reaches nobody else.

A task is cancelled when it or a task above it carries the mark. [How that is asked](../native/tasks.md#cancellation)
without a long walk is a chapter of its own.

### Cancellation points

They are the polls, the end of a join, and an `AWAIT`. A marked task is not started, and a cancelled task that sleeps at
an `AWAIT` is woken to stop there.

### How the polls are raised

The completion that fixes the outcome raises `pa_gc_pending`. The flag stays up until

- the group is joined, and
- every worker that was running a task at that moment has passed one cancellation point.

Only a worker that runs a task owes that look. One that is idle or searching counts itself as running before it looks at
the task it will start.

The main thread in the program's own task may sit in a read, and holds nothing up.

A poll raised for a cancellation alone takes no lock and collects nothing (`pa68_gc_due`).

### A future run in place that is not cancelled

A cancelled task may be running, in place, a pending future from outside the cancelled part. That run is given up:

- The future unwinds at its next cancellation point. What this run made is cancelled with it.
- It is pending again and queued, and whoever awaits it next runs the body from its start.

A body is an isolated computation, so nobody sees what the first run did. An outcome that was published is never given
up.

## Futures that nothing reaches

A future is no root of the collector by being queued or running. It is kept as far as something outside its own
computation reaches it.

- A pending future that nothing reaches is dropped.
- One that runs is cancelled with what it made, and stops at its next cancellation point.
- What it holds stays marked until it has stopped.

A program cannot tell: a future that is never awaited has no visible effect, and its failure is not reported.

### How a collection finds them

It takes what the pool holds apart by computation: the future that something is part of, or the program's own task
(`computation_of`). A worker's chain of frames is one part, that of its lowest task.

What is no future's is marked first. The other parts are marked as their futures are found marked, until no more are.
What is left over nothing reaches.

A record's links that are no references of the language (`below`, `owner`) are hidden from the collector.

### Who asks for the collection

A program that drops futures may allocate too little to make one due. So while futures that idle workers started are
running, a watcher asks now and then. It is a thread and no worker.

It asks more seldom the longer collections take, which bounds what it costs (`PA68_REACH_NS`; 0 turns it off).

### Where it is not done

In programs through C, which never collect, and with `PA68_GC=off`. There such a future runs on.

A future that a variable of the program still holds is not stopped, although nobody will await it.

## Parallel clauses

`pa_x_par` runs the constituents of a `PAR` as *fibers* of the main thread. Each has a machine stack and a data stack of
its own.

### When they take turns

- at a `DOWN` that would halt (`pa_x_sema_wait`);
- at the end of a constituent;
- at a parallel clause of its own;
- at a call of a C function that is marked `BLOCKING`;
- at a [read that waits](../transput/streams.md#reads-that-wait), and at the opening of a named pipe.

They run in the order in which they were made. `UP` makes the halted ones runnable.

### When none can run

The main thread waits as long as something may still come:

- the return of a C function that a constituent is in;
- a [callback of another thread](callbacks.md#calls-from-other-threads), while a durable trampoline lives.

Otherwise it is `F-deadlock`, and the message names every `DOWN` that is halted. The same holds for a program that is
halted at a `DOWN` outside every parallel clause.

### A jump out of a constituent

It ends the fibers it leaves, and resumes the one that owns the target's frame (`pa_x_jump`).

#### What is left, and has to come out

A fiber that is left runs no PA/68 code any more. But it cannot be ended where it stands

- in a C function: out on a helper, come home for a callback, or halted in one;
- at a join, or at a poll with a group begun: the units write into its frame.

Such a fiber is *cut*. It runs again and comes out by itself: its callbacks yield their pending values, its functions
return, it gives its groups up. The fibers of its own clause come out before it.

#### Who ends the trampolines of its calls

The text of a fiber ends the trampolines of a call behind the call's return. The text of a fiber that is left goes on
behind no call, or only as far as that.

| Where the fiber stands | Who ends them |
|---|---|
| it is cut | its text behind the return, or the fiber as it comes out (`calls_end`) |
| its function has returned, and it has not run again | who leaves it (`left_calls_end`) |
| anywhere else in its text | there are none: a trampoline is made right before its call |

The list of every state is beside the rule, in `rt/c/pa68par.c` ("what is waited for").

#### Who waits for that

| What leaves | Which fibers | Waits |
|---|---|---|
| a jump | the constituents below its target, and the callbacks that threads have asked of their calls | yes |
| an input of a session that fails or stops | all others | yes |
| a jump to `fin` | all others but the callbacks that have not begun | no |
| a program that fails, stops or ends | all others | no: the process ends where it stands |

Who waits does so as any constituent (`leave`): the others go on, and callbacks are served.

A failure of an input is told when the C functions have returned that are inside a callback, and before those that are
merely out.

#### Whose tree goes on

The tree of the fiber that leaves others is neither left nor ended (`goes_on`), whoever made the call that it came by. It
is the tree of

- the running fiber, until it is done;
- the fiber in which the end of an input is told;
- the fiber that elaborates the postludes, which is the program then, also where a callback jumped to `fin`.

The thread of such a callback is answered all the same.

### A C function that waits

A call marked `BLOCKING` in a constituent is made by a *helper* thread. `pa_x_block_begin` hands the fiber to the
helper, which goes on with it on the fiber's own stack and makes the call. `pa_x_block_end` gives the fiber back.

- The other constituents run meanwhile.
- A constituent does not end while its function has not returned, because the function may write into what it was lent.

#### Outside a parallel clause

The main thread makes the call itself, and a collection may run beside it.

While a trampoline lives, and once a durable one has been made, a helper makes this call too. So the main thread is free to
[answer callbacks](callbacks.md#when-the-main-thread-answers).

### For the collector

Suspended fibers are roots (`pa_x_fiber_roots`).

## How this is checked

- `make check-workers` runs the tests of tasks with several counts of workers, also with a collection at every
  allocation.
- `tests/native/pool_test.c` drives the pool with random trees of groups, loops and futures, whose outcomes it computes
  apart.
- `make check-beside` holds what lies behind a long iteration: every order of the race between the worker and the thread,
  programs whose iterations wait for one another, and the instructions that a short loop pays.
- `make check-par` compares generated parallel clauses on the engines.
- `tests/gc/given_back.a68`, `dropped_storage.a68`: a run given up, and what a dropped future held.
- `tests/native/block_test.c`: a collection beside a call that waits.
