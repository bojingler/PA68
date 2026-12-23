# Frames, starts and calls

What the native backend writes for a program, and what a routine pays when it is entered. [The emitter](emitter.md) has
the layout of a frame.

## The routines a program needs

Only routines that the program can reach get a body. The standard prelude has very many, and a program uses few.

### What is needed

`needed_routines` in `src/ir/ir.a68` finds them. They are the units' own routines, and what a needed routine

- spawns, or runs beside others;
- uses as a routine value, otherwise than by storing it into a slot;
- stores into a slot that a needed routine loads.

### The others

In the native text the name of such a routine stands before a jump to a failure of class `implementation`. So a wrong
"not needed" is told at the first call. The C text leaves it out.

### Where every routine is needed

- In a session, because later inputs may use what is declared.
- In a runtime core that is written natively (`pa68c --native --runtime`).

### How it is checked

`tests/tools/needs-check.py` reads from the text which routines of `tests/run/needs.a68` have a body. It bounds the
bodies of a program of one line.

## What a start costs

### What a start does

1. The loader binds the executable.
2. The runtime sets up the data stack, the collector and the pool. Workers are started with the first task.
3. The runtime core elaborates the units that it needs.
4. The program's own prelude, its modules and the program are elaborated.

### What keeps it short

- Only the needed units of the runtime core are elaborated. It has no copy of the standard prelude.
- The constants of the elementary functions are written into the core as rows of limbs (`rt/core/gen_realconsts.py`).
- The platform record is read by the runtime itself (`rt/c/pa68platform.c`), once in a process, when somebody first
  asks.
- The heap takes pages as they are used ([below](heap.md#where-the-heaps-memory-comes-from)).

### Holes for C functions

A program has a table of the C symbols that it names, in called routines or not, so that the linker resolves every one.
The loader relocates it at every start.

### How it is checked

`make check-start` bounds the page faults of a start, the storage it holds, its instructions and its calls of the system.
Its time is held against a C program's that asks the system for as much (`tests/tools/startcost-check.py`).

One of its programs is made of modules compiled apart.

## The units of a runtime core

`pa68c --runtime` writes the C text of a core. The routines that its module declares under an identifier are exported as
`pa68rt_IDENTIFIER`.

### Which units it has

The needs begin at the exported routines. A unit is needed where a needed routine is declared in it, or loads a slot of
its frame. A needed unit is elaborated whole.

Of another unit only the head of the frame is there, for the static chain. So a unit of the core must not rely on an
effect of its own elaboration.

### How a mistake shows

- The text names the units that it elaborates, and why. The recipe compares them with `RT_CORE_UNITS` of the Makefile.
- A text that reads a slot or names a routine left out does not compile.
- The recipe of the library compares what its C objects call of the core with what the core exports.

`tests/tools/core-check.py` tries the rule on small cores in `tests/core`.

## What a prologue clears

### Why it clears at all

The collector may read a frame at every poll. A cell that it takes for a pointer must hold one, or zero.

### What is cleared

A frame is taken as cells of sixteen bytes. The prologue clears

- the head, the places of declarations, and the scratch areas;
- of the places of values, those that the frame map names, because a value there may hold a pointer.

Any other value is written before it is read. Until then its place holds what the stack held.

### Rows that a routine declares

Each gets its zero pattern by a call of `pa_init_d` at every entry, whether its declaration is reached or not. So a row
that is rarely needed belongs into a routine of its own.

### With which instructions

| Cells side by side | Instructions |
|---|---|
| one or two that hold values | a store for each word that may point |
| a short run | vector stores, one after the other |
| a longer run | a loop of vector stores |
| a very long run | one string store |

The bounds are in `written_out`, `words_run` and `string_from` of `src/backend/amdsysv.a68`. A string store has a start
that only a long run pays back, and loads behind it wait.

`%xmm0` to `%xmm7` carry arguments. So the stores use `%xmm15`.

### Frames that are not cleared so

- [A bare routine](#bare-frames) clears its head and its declarations.
- A thunk clears nothing: it fills its frame.
- The frame of the program, of a module elaborated once, and a frozen environment are zero when they are made.

### How it is checked

`tests/tools/clears-check.py` reads every prologue of several texts, and compares the cells with the frame maps. It
fails where a cell is missing, and where one is cleared without need.

Its counts in the Makefile are exact. Find out why they moved before you change them.

A cell read uncleared shows in no output, because the collector passes over a word that points nowhere.

So for a change here, run the tests with prologues that fill the frame with a pattern first.

| Program | What it has |
|---|---|
| `tests/run/early_slots.a68` | a bare routine that reads a slot before its declaration: it shows an uncleared cell without a pattern |
| `tests/run/frame_values.a68` | values that are written narrower than a word, or in part |
| `tests/gc/long_frame.a68` | parameters read behind a string store in the prologue |

## One place for what is never needed at once

Values that are never needed at the same time share a place in the frame (`value_ranges` and `share_places` in
`src/backend/amdsysv.a68`).

### When a value is needed

From its instruction to every reader of its place, along every path. The emitter walks back from each reader over the
blocks of the routine.

A block that the walk meets is one the value lives in from beginning to end, also where a jump closes a loop.

### Who reads a place

- An instruction that names the value.
- One that names a field read inside the value.
- One that reads through the value as a base.
- For the row of a slice read through its address, the readers of that address. The collector must keep the row so long.

### Who may share

Two values whose intervals do not meet, and which are of one class:

| Value | Shares with |
|---|---|
| one that may point | values of its own mode |
| a plain one | plain values of the same size and alignment |

The places that may point lie first. The frame map and the prologue name each place once.

### What is not shared

- The places of declarations, which inner routines and later inputs of a session reach.
- The head and the scratch areas.
- The frames of a session's program and modules, which are static.

A value that lives in the whole routine, because a jump may come from any call, has its place to itself.

### When you add to the emitter

A new way of reading one value through the place of another must be named among the readers (`owners`). So must an
instruction that keeps an address into a value's block.

### How it is checked

With the optimiser, and under the collector's stress mode. The generated programs have loops that a jump closes, too.

| Check | What it has |
|---|---|
| `tests/run/places_loops.a68` | identities that are read in loops |
| `tests/run/places_fields.a68` | fields read inside a structure or through a name |
| `tests/run/places_jumps.a68`, `places_own_loop.a68`, `places_jumps_body.a68` | loops that a jump closes, also in a parallel body |
| `tests/gc/places_rows.a68`, `places_classes.a68` | blocks held by one value alone, and values of different classes |
| `tests/tools/interpframes-check.py` | bounds on frames of the interpreter |

## Bare frames

A routine in which no collection can come is not linked into the collector's chain. Its map is not read, and its values
are not cleared.

### Which routines

- Every instruction is of a kind that neither allocates nor polls, and calls no compiled code (`bare_op`).
- Its holes are operations of plain modes (`bare_hole`).
- It has no loop, and no jump comes to it.

### Why that is right

The allocator never collects. Compiled code collects at its polls only. The runtime core polls for a cancellation only.

An instruction or a hole that may poll or run compiled code must stay out of the two sets.

No output shows a routine that is wrongly bare. `tests/tools/frames-check.py` holds which routines of
`tests/gc/bare.a68` are.

## Closures and environs

A routine that makes a closure takes an environ of its own: an age and a mark of the data stack.

It does not where the closure has primal scope and its static link lies further up. Such a closure reads nothing of its
maker.

So these cost no environ:

- the call of a copy that the optimiser made of a routine;
- the routine of a module, where an access clause invokes it;
- a routine of C taken as a value;
- a unit of a format that needs nothing of its routine.

## The scope of a united value

Where a united value that may hold a name is assigned, its scope is asked.

If every constituent with a scope is a name, the emitter reads it in place (`names_alone`). It tests the tag against a
mask, and reads the age beside the name.

The union must not have more constituents than the mask has room for.

A union with a routine, a future or a structure that holds a name calls `pa_scope_d`.

`tests/run/union_scope.a68` and `fail_union_scope.a68` have every kind.

## What a jump over a declaration costs

A jump may pass over a declaration. Where the compiler sees an application that may then come too early, the declaration
has a mark.

### The mark

A truth value in the frame. It is `FALSE` where the clause begins, and `TRUE` behind the declaration. A marked
application tests it: a load, a comparison and a branch.

The optimiser moves no code out of a loop. So a loop that reads such a value tests it at every turn.

### In a session

The later inputs test the marks of an earlier one, because a jump of that input may have passed over its declarations.

### Declarations without a price

Those that no jump can pass over have no mark. `doc/ir.md` says how applications are found.
