# The heap

Where the storage of the collector's blocks comes from, and where it goes. The code is `rt/sys/src/gc.rs`.

## Where the heap's memory comes from

### Arenas and granules

The heap maps arenas from the system. Each is larger than the one before, up to a bound. Addresses cost nothing until a
page is used.

An arena is cut into granules:

- a span, which holds blocks of one size class, is one granule;
- a large block is a run of granules;
- a very large block is a mapping of its own.

### Which pages are resident

`PA68_GC=resident` counts them: [the count of pages](collector.md#the-count-of-pages).

`PA68_GC=verbose` says at its end how much of the arenas is mapped, how much is kept free, and how much was given back
in all.

### Pages are used when blocks are

An arena is the system's zero pages. A page is left alone until a block on it is handed out. A span is cut up as its
blocks are asked for.

### No huge pages

Arenas ask the system not to use huge pages. One would be resident whole at its first touch, and many workers touch a
little each.

## What a new block holds

### The contract

Every byte that was asked for is zero when the block is handed out. The runtime relies on it: it writes only what is not
zero.

The bytes between the size asked for and the size of the block are not promised.

### When a block is cleared

A block is free and zero, in use, or free and used. It is cleared at its handing out only if it, or its granule, has
been used before.

It is not cleared at the sweep, because every worker waits then.

### When a block is touched

A fresh page that is read before it is written costs a second page fault. So some blocks are written to at once, one
zero a page:

- blocks of the size classes;
- blocks that hold pointers, once a collection has run, because the collector will read them.

A large block of plain values is left as it is. A large row of which a program uses little takes little.

## What goes back to the system

### What is kept

What a collection finds empty goes to the heap's own free runs, joined with its neighbours. The next block takes the run
that fits best, used granules first.

### What is given back

- At the end of a collection: what the program will hardly take before the next one, and half of what nobody took
  through several collections.
- When the program takes fresh pages while used granules lie free in pieces: as much of those.

### Only what the system took

`give` is the one place that gives pages back. A granule counts as zero pages only where the system says that it took
them.

A locked page, or a sandbox that refuses the call, leaves a used granule. It is cleared later, like any other.

## Threads

A thread has a cache for each size class: a list of used blocks, and a range of fresh ones. It fills them under the
allocator's lock, and works without it in between.

A large block is taken, cleared and touched under the lock. So workers that ask for many at once take turns, and the
program holds less.

## What a program can notice

### Read before written

A large row of numbers that is summed before it is filled costs more than one that is filled first.

### Little used, then given up

A used granule counts as used as a whole. Another row on its storage is cleared as far as it is asked for.

### Small blocks

A small block is resident as a whole, also where the program uses little of it, because its pages are touched at its
handing out.

A program that keeps every second block and replaces the others by larger ones pays for storage that is given back and
taken again.

### Many threads at once

Threads that touch fresh storage at the same time wait for each other in the system.

### Many programs at once

A row that is taken again is cleared by hand. Where as many programs run as the machine has threads, that meets the
machine's memory.

### Limits on addresses

Under `ulimit -v` or `ulimit -d`, a program with blocks of many sizes may be refused a little earlier, because an arena
reserves addresses. A refusal is `F-resource-exhaustion`.

## When you change it

- The poll's byte, the allocator's lock, the flags that every allocation reads, and the collector's pointer have a cache
  line each (`Line` in `gc.rs`). Otherwise every refill would slow the polls of other threads.
- `gc ()` is always put in place, and the making of the collector stands apart, so that an allocation does not pay for
  it.
- A new way for storage to change hands goes through `hand_out` and `give`.
- A new state of a granule is told to `take_run`, `lookup` and `audit`.
- A refusal by the system must be tried: `tests/native/fresh_test.c` refuses the calls itself.
- Time it with one thread and with many, reading first and writing first, and on both sides of every size boundary.

## How it is checked

| Check | What it holds |
|---|---|
| `tests/native/fresh_test.c` | the contract and the giving back, against a model |
| `tests/gc/reused.a68`, `locked.a68` | storage that changes hands, and pages that the system does not take |
| `tests/tools/heapcost-check.py` | page faults and resident storage of several programs |
| `tests/native/resident.c`, `workers.c` | the count of pages, and what many threads hold |
