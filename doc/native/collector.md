# The collector

The collector finds the blocks of the heap that nothing refers to any more. It is precise: it knows of every word of a
frame whether it may hold a pointer. How values lie in storage is in [Storage](../cabi/storage.md).

## When it runs

### The poll

Compiled code collects at its polls only. A poll reads the byte `pa_gc_pending`, and calls `pa_x_collect` where it is
set.

| Where a poll stands | Why |
|---|---|
| before an instruction that may allocate | the allocator itself never collects |
| at the head of a loop whose body does not allocate | another worker may wait for this one |
| at the entry of a routine that calls routines | a recursion without a loop must notice a collection and a cancellation |

At the entry the frame is linked, and its places hold parameters or zero.

### Programs through C

They do not collect. They poll for a cancellation at the head of loops, and at the entry of a routine that calls
routines.

### What makes a collection due

See [when a collection is due](domains.md#when-a-collection-is-due).

## What it does

1. `pa_x_stop_world` stops the other workers, at their polls or where they wait.
2. It marks from the roots.
3. It sweeps, and gives storage back.

### The roots

- The live task records of the pool.
- Every worker's chain of frames, and its data stack.
- The frames of the program and the modules (`pa_native_globals`).

### The frames

Every frame has a link to the frame before it, and a frame map. The map names the places that may hold a pointer, each
with the descriptor of its mode. Scratch areas are read as words.

A jump out of a routine restores the chain. [A bare routine](frames.md#bare-frames) is not in it.

### The blocks

Who allocates names the layout: a descriptor, or "words". Records of tasks and their arguments are read as words.

A block whose elements hold no pointer is marked and not read (`pointer_free` in `rt/sys/src/gc.rs`). So a large row of
numbers costs a collection nothing.

### The data stacks

The near end of a data stack is read word by word. The elements of a local row that hold no pointer lie at its far end,
which no collection reads.

## Modes for tests

`PA68_GC` takes a list:

| Value | What it does |
|---|---|
| `off` | never collects |
| `stress` | a collection after every allocation |
| `poison` | fills what is freed or given back, and checks the account of free storage |
| `verbose` | reports every collection, and a summary at the end |
| `sites` | reports the blocks by layout |
| `resident` | counts the pages of the arenas that the system holds |
| `growth=N` | the allowance between collections, in live heaps |

A build of the runtime with `PA68_GC_POISON` in its environment always fills and checks.

Of the tools of the bootstrap stage only `pa68i` has this collector. The others do not know `PA68_GC`.

### Under the stress mode

A thread that waits beside a worker that collects all the time may wait for that worker's whole loop.

### The count of pages

The collector counts for itself, because the system's own count of a process is short by what each processor has not
carried over. It counts before it gives storage back, and at the end.

Where it gives back inside the allocator, other threads go on meanwhile. What they write between the count and the
giving back is not in the figure.

A page that was read and never written counts as resident. A program with many workers holds what its schedule makes it
hold, so a bound on it is loose.

## The threads of the collector

### Who may allocate

A thread that takes part in the collections: the program's main thread, and the pool's workers. A worker says so by
`pa68_gc_thread_known`.

### Any other thread

It is refused where it takes its first cache, or asks for a large block. The program ends with class `implementation`
and exit status 70. Nothing would stop such a thread where the world stops.

### Which threads that could be

Only a thread of foreign code that calls the runtime's internal entries by name. Programs do not export them to a
library. The interactive engine and an installed `pa68i` do.

A callback from a thread of a C library is served on the main thread.

### What is not noticed

While no worker has started, nothing asks which thread allocates. Such a thread takes no cache, but it runs beside the
main thread without a lock.

Foreign code on the main thread, in a call marked `BLOCKING`, may allocate beside a collection too.

### The end of a thread

Its cache goes back as a sweep would give it back. A destructor of the threads' library does this, whichever way the
thread ends. A thread that has taken a cache waits for a collection that runs.

A thread that allocates after that is refused.

### A fork

The child has the forking thread alone. The allocator's lock is held across the fork, and the child forgets the caches
of the other threads.

A device's shared memory is not there in the child. The collector reads and writes there through the layer of devices alone,
whose entries do nothing in the child (`rt/c/pa68vec_fork.h`).

## How it is checked

| Check | What it holds |
|---|---|
| `make check-gc` | the programs of `tests/gc`, with `stress` and `poison`, and bounds on what is read and held |
| `tests/tools/gc-check.py` | the figures of the `verbose` report |
| `tests/native/gc_test.c` | layouts, interior pointers, marks, the sweep |
| `tests/native/threadend_test.c` | refused threads, the end of a thread, a fork |
| `tests/native/ds_test.c` | the two ends of a data stack, against a model |
| `tests/ffi/callbacks_threads_end.a68` | threads of a C library that call back and end |
| `tests/ffi/thread_allocates.a68`, `thread_allocates_jit.a68` | a foreign thread that wants to allocate |
| `tests/run/fail_cancel_rec.a68`, `tests/gc/recpoll.a68` | polls at the entry of routines, in a recursion |
| `tests/gc/rows_of.a68` | rows that must be walked |
| `tests/gc/far_rows.a68` | rows at the far end of a data stack, with ranges, recursion, jumps and tasks |

What the collector reads for nothing shows in no output. So `tests/gc/large.a68` and `far_large.a68` are held to the
counts of the report.
