# The pool

Which worker runs a task, when a worker sleeps, and how a long row is copied. What a task is, is in [Tasks](tasks.md).

## The workers

`PA68_WORKERS=N` says how many there are, the program's own thread among them: 1 unless set, and 0 for as many as the
machine has cores.

They are started when the first task is queued, or with the first [long copy](#the-long-copy) or helped computation.

They are not bound to cores. Where several programs run at once, the system's scheduler balances between them, and a
bound worker could not follow.

## The queues

Every worker has a queue for children of groups and one for futures. A task is queued with the worker that creates it.
Four rules say who runs it.

### The creator, at the join

It runs the children of the group that are still queued, the least index first. The choice of the failure needs that
order: a child behind a failing one is cancelled only once the failing one has run.

The join looks at each of them. Their order in the queue does not tell the least: the parts split from several chunks
come as their chunks were split.

### The worker of a chunk, behind it

It runs the parts that were split from the chunk and that nobody has begun, the least index first, before it looks for
anything else. The chunk's record remembers them.

The choice of the failure needs this too. Every other worker, the creator among them, may be in a task that ends only by
being cancelled, and what cancels it may be the failure of such a part.

### An idle worker

It takes the oldest task that a worker has queued, child or future. What was queued earlier lies nearer the root, and is
the larger piece as a rule.

A future has the same claim as a child, because `ASYNC` starts a computation. The price is paid by a program that makes
futures and never awaits them: they take idle workers from children that somebody waits for.

### A blocked worker

It runs only what its wait needs:

| It waits at | What it runs |
|---|---|
| a join | the children of the group that are still queued, then tasks below the blocked one |
| an `AWAIT` | tasks below the awaited future, where that future lies below the blocked task; else none |

*Below* is meant through children of groups, never through a future.

- Such a task cannot hold the handle of a future that this worker is running, so it never waits for a task above it on
  the same stack.
- Anything else is never run in place. It might never end, and the blocked task would not return.

### What follows

No task waits for another worker to come. Whoever queued it runs it, or the worker of the chunk it was split from, or it
is a future, which its awaiter runs. The other workers are there for speed.

### The order of a queue

The groups lie in a queue as its worker has begun them, one inside the other, the innermost newest. The children of one
group lie side by side.

A part split from a chunk is queued with the worker that created the loop. It goes under whatever that worker has queued
since the chunk.

So the newest task tells which work its worker is at, and whose wait may need what lies there.

### Entries that stay behind

A future that its awaiter has run may leave its entry in a queue. It goes

- at once, where it is among the newest entries;
- with the next collection;
- before a full queue grows. A program through C never collects, so this is its only sweep.

### Locks

A queue has a lock of its own, held for one operation. A child that ends takes none, unless something is to be told.

The pool's one lock is for what all workers must see alike:

- who sleeps and who is woken;
- an outcome that is fixed, and a chunk that is split;
- the world that is stopped;
- the request of a callback.

## Sleeping and waking

A worker with nothing to run looks through the queues for a while, at a join or an `AWAIT` too.

Then it sleeps on a condition of its own: as idle, or as the sleeper of the task it is blocked in.

| Who sleeps | Who wakes it |
|---|---|
| an idle worker | a task that is queued, unless a worker is searching already |
| at a join | the last child of the group |
| at an `AWAIT` | the end of the future |
| either of these two | a task queued below its task, when no worker is idle |

### While tasks are queued

While a task is queued that the wait of a sleeping worker needs, one worker is on its way to look for tasks. It searches,
or it has been woken for a queued task.

Behind its look it hands the search on, while tasks are left: to an idle worker, or, where there is none, to a sleeper
that may take one. A searching worker does so where it is the last.

So tasks that keep coming wake the workers one after another, and never all at once.

#### Under a future run in place

What a worker queues below a future that it runs in place hides the tasks under it. A worker that goes to sleep, or was
woken, looks there too, down to a limit.

### No wake-up is lost

Both sides store first and load second: queue the task, then look for a sleeper; announce the sleep, then look at the
queues once more. So one of them sees the other.

## Stopping the world

The worker whose poll takes the request for a collection waits until every other one is parked or has stopped at a poll
(`pa_x_stop_world`).

Then the collector has the roots of all, suspended constituents and a session's own stack among them.

- The flag of the polls stays up while the collection waits for the workers.
- Loops whose bodies never allocate poll at their head, so that they do not hold it up.
- Small blocks come from a cache of each thread, which the sweep empties.

## The long copy

Copies of rows whose elements are copied as bytes go through `pa_mem_copy`. A long one is shared with idle workers
(`pa_x_long_copy`): it is cut into slabs, and in each round every participant takes one.

### How many take part

In how many workers it gains is measured by the copy itself. The caller times the rounds:

- One more worker is tried, and kept while the copy gets faster.
- Where that does not pay, one fewer is tried.
- The next long copy starts from the count that was kept.

### Where they run

What a copy exhausts is the path to memory of a *chiplet*, the cores that share a third-level cache.

So every participant is bound to a chiplet for as long as the copy runs, a new one to that with the fewest. Afterwards
it is free again.

A copy that would fill most of that cache is stored past the caches.

### What it keeps to

Nothing but time depends on it. Helpers run no compiled code and touch only the two ranges. The caller never parks, so
no collection starts while a copy runs.

### The helped computation

The long copy is one use of it: a caller shares slabs of work with idle workers, one computation at a time. The other is
the [host's part of an offer](../vec/offer.md#the-pools-helped-computation), which has no rounds and binds nobody.

## Copies that are not made

| Case | What happens |
|---|---|
| an assignation of rows without gaps, with as many elements | the elements are moved at once (`pa_assign_flat`), also where the ranges overlap |
| `c := a`, two names of rows whose elements are copied as bytes | the elements are taken from the name's own storage, and copied once |
| a row [lent](../ir/captures.md#rows-that-are-lent) to the bodies of a loop | nothing is copied; the creator waits meanwhile |

## Variables for tests

| Variable | What it does |
|---|---|
| `PA68_POOL_VERBOSE=1` | reports at the program's end what the pool did |
| `PA68_MEASURE_NS`, `PA68_CHUNK_NS` | how long the first iterations of a loop are measured; what a chunk should take at least |
| `PA68_SEARCH_NS` | how long a worker searches before it sleeps |
| `PA68_REACH_NS` | how often the watcher asks for a collection; 0 is never |
| `PA68_MEM_LONG`, `PA68_MEM_SLAB` | from which length a copy is shared, and the size of a slab |
| `PA68_MEM_WORKERS=N` | every long copy by N workers, nothing measured |
| `PA68_MEM_PAST_CACHE` | from which length a copy is stored past the caches |
| `PA68_PLACES=0` | participants are not bound to chiplets |
| `PA68_MEM_VERBOSE=1` | reports every long copy |

### What the report counts

- tasks, by who ran them: the worker that queued them, an idle one, one blocked above them;
- sleeps, groups left before their join, workers still at work at the end;
- loops, those cut into chunks, and chunks split;
- runs of futures given up, futures dropped and stopped, collections the pool asked for;
- ends of stacks in tasks;
- steps over chains of tasks.

## How this is checked

- `tests/tools/pool-check.py` reads the report and asserts that a path was taken.
- `make check-workers` forces the lengths low, so that short copies are shared too, and also runs long ones as they are.
- `tests/run/rowassign.a68`: a name assigned to itself, trims that overlap, a flexible name that takes a part of itself,
  rows of rows.
- `tests/run/lend.a68` and `tests/effects/lend.a68`: rows that are lent.
