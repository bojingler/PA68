# Storage

Where a value lies, how long it stays, and what an assignation does with it.

## Three places

| Place | What lies there | Until |
|---|---|---|
| the heap | what `HEAP` generates; every stowed value made on the way: copies, displays, concatenations | nothing refers to it |
| the data stack | what `LOC` generates | its environ ends |
| static storage | the frames of the program and of modules that are elaborated once | the program ends |

The frames of routines lie on the machine's stack: [Frames and routines](routines.md).

### The first contents

Storage starts with the *zero pattern* of its mode: zero bytes, but a blank for a `CHAR` and `[1 : 0]` for a row.
`init_K` writes it where it is not all zeros.

## The data stack

A thread has one, a region of 1 GiB of addresses; a constituent of a parallel clause has one of 256 MiB. Pages take
storage once they are used. `pa_ds_alloc` takes from it.

### Marks

A frame notes the top of the data stack at its entry and at every `enter`. The storage is released to that mark by

- `leave`;
- a label that a jump reaches;
- the return of the routine.

A name of the data stack is good for as long as its environ, and the scope checks see to that.

### A routine that a jump enters

Such a routine also notes the top of its own part (`own`, beside the jump buffer): behind each of its generators, behind
`leave`, where a label releases brackets, and behind the call of a module's routine.

A label that a jump comes to sets the top to it. So what the routines had taken that the jump left is given back at
once, also where the label's clause has no bracket.

### Brackets without storage

A clause of labels, a loop's control or a conformity alternative may have to be
[an environ for an event routine](../transput/inside.md#environs-without-storage). It then has two entries:

- an *age entry*, with an age of its own, which a witness finds while the clause runs;
- over it a *copy entry*, with the age of the environ around, so that a local generator in the clause belongs there (RR
  5.2.3.2.b).

Neither has a mark. `leave` with `a` = 1 takes them off without releasing anything. A label that releases brackets goes
to the mark of the outermost bracket it leaves that has one.

### Two ends

All that was said is about the *near end*, which grows upwards. A collection reads it word by word.

The elements of a local row that is not empty come, where they hold no pointer, from the *far end*
(`pa_ds_alloc_plain`). It grows downwards from the end of the region, and no collection reads it.

Programs of the C backend take everything from the near end, because they have no collector.

#### How long a far block lives

- A block of the far end names its owner, the row's descriptor at the near end. It lives as long as that place is taken.
- Whoever takes from either end first gives up the blocks whose owners lie at or above the near top (`pa_ds_settle`).
- The blocks are a list, the newest first, and a word at the end of the region names the newest.

So nothing releases the far end by itself. A new way to release the near end needs nothing for it. A new way to raise
the near top without taking storage would keep far blocks longer.

### After a failed input

A module's prelude that is cut leaves its frame in static storage, with the brackets open that it was in. Because of
that, a session ends the brackets of the frames of an input that failed or stopped (`pa_x_units_cut`).

## Assignations

| Destination | What `assign_K` does |
|---|---|
| a name of a flat mode | stores the value |
| a name of a row that is not flexible | compares the bounds and copies the elements into the storage that is there |
| a name of a flexible row | makes a new copy and a new descriptor |
| a name of a structure | goes field by field |
| a name of a stowed union | makes a new copy of the whole value, whose constituent may be another one |

Source and destination may overlap, and no program can tell:

- Flat elements that lie without gaps on both sides are moved at once (`pa_assign_flat`).
- The elements of any other row go through a copy on the data stack, whether the two overlap or not.

### Flexible rows of rows

The Report assigns the elements of a value to variants of an element of the old row, or of its *ghost* where it has none
(RR 2.1.3.4.c, 5.2.1.2.b).

So where the elements have bounds, the new ones must have those of the old:

```algol68 fails F-bounds
BEGIN
  FLEX [1 : 0] [1 : 3] CHAR lines;
  lines := "abcd"
END
```

### The place of the ghost

A mode is *bounded* where an assignation compares a descriptor somewhere inside it: a row that is not flexible, or a
structure or a flexible row that holds one.

A flexible row of bounded elements has the place of one element also while it has none.

- A generator gives that place the bounds of its declarer.
- An assignation to the name leaves it the bounds of the old value (`variant_K`, `pa_variant_d`).
- A copy of a value gives it the zero pattern, which takes any bounds.

A row that is not flexible needs no ghost, because it never gets an element.

### How it is assigned

1. A new row is made with the bounds of the value.
2. Every element becomes a variant of the first place of the old row: its first element, or the ghost.
3. The elements of the value are assigned to them.
4. The name refers to the new row.

So an assignation that is refused leaves the name as it was, which a session shows. A value without elements leaves the
ghost.

Where the bounds are not checked, the value replaces the old one whole. Strings and rows of strings are not bounded.

### One rule

`compares_bounds` in `src/sema/modes.a68` says which modes are bounded, for the reference interpreter, both emitters and
the optimiser. The optimiser keeps a flexible variable in a slot only where an assignation to it is a plain store.

## Strings

A `STRING` is a flexible row: a descriptor over elements of four bytes, which is copied where its name is dereferenced.
The characters of a denotation lie in constant data.

### Appending

`s +:= t` grows the name's storage in place (`pa_string_append`) where

- the lower bound of `s` is 1;
- its characters lie in their block from the start, without gaps;
- the block has room for more (`pa68_gc_capacity`).

Otherwise a block of twice the size that is needed takes its place. The bounds are those of `s + t`.

No program can tell. A flexible name owns its storage, and only transient names refer into it. `+`, `*` and `PLUSTO`
make new rows.

Comparisons and concatenations are routines of the runtime core. They cost more than what a C library has for them.

## The heap and the collector

The heap of both compiled engines is the collector's (`rt/sys/src/gc.rs`), which marks and sweeps and moves nothing. Two
chapters of the native backend have it: [The collector](../native/collector.md) and [The heap](../native/heap.md).

### Programs through C do not collect

They have no safepoints for a collection. What they take from the heap stays taken until they end.

### What an allocation says

| Call | The block's layout |
|---|---|
| `pa_heap (n)` | every word may be a pointer; the C backend's code and the runtime's plain sites |
| `pa_heap_raw (n)`, `pa_new_row1` for small elements | no pointers |
| `pa_heap_d (desc, count, size)` | so many values of a mode's descriptor (`rt/c/pa68desc.h`) |

Every byte that was asked for is zero when the block is handed out. What lies between that and the block's capacity is
not promised.

A name may point anywhere into a block: a map of the spans finds the block of any address.

### What the runtime must keep to

- An allocation never collects. It raises `pa_gc_pending`, and compiled code polls.
- At a poll every live value of a routine lies in its frame.
- The runtime never holds the only reference to a block over a call into compiled code.
- What it keeps itself it registers as a root (`pa68_gc_root_range`): the buffers of files, the frames of the runtime
  core.
- The static link of a frame counts too, because a frozen environment is a block of the heap.

### The head of a frame

It is the same on both engines, so that the [check of an event routine](../transput/inside.md#the-registry-of-frames)
can read the ages of a frame without knowing its routine:

| Offset | What it is |
|---|---|
| 0 | the static link |
| 8 | the frame's age |
| 16 | how many brackets are open |
| 24, 32 | the dynamic link and the frame map; frames of C leave them unread |
| from 40 | the ages of the brackets, and behind them their marks of the data stack |

## How this is checked

- `tests/run/flex_ghost.a68`, `fail_flex_*` and `tests/repl/flexghost.in`: ghosts, and an assignation that is refused.
- `tests/run/labels_release.a68`: labels that release brackets.
- `tests/native/ds_test.c`: the two ends of the data stack against a model.
- `tests/native/fresh_test.c`: blocks are zero when they are handed out.
- The rest is with [the collector](../native/collector.md#how-it-is-checked).
