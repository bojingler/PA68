# What no output shows

A program can write the right text and hold too much storage, read a file a byte at a time, or be right by chance. These
checks look at such properties. The targets are in [Validation](../validation.md).

## What a compilation asks of the system

### Why it is bounded

A tool of the bootstrap stage gives nothing back, so every page it asks for stays, and every page is a page fault. The
checks run very many compilations side by side, which then contend for pages.

[What `ga68` copies](../bootstrap.md#what-ga68-copies) has the rules that keep the storage small.

### Storage

`tests/tools/toolcost-check.py` bounds the page faults and the largest resident set of every tool, on

- a program of one line, a longer one, and one with modules;
- a parallel loop with a long body, with its texts for devices;
- sessions with and without inputs;
- the runtime core.

A bound grows with the texts given. `--table N` measures the bounds anew. A change that must raise one says why.

What would move the figures without a change of the tools is kept from them: settings of the allocator, huge pages, and
the length of the path by which the prelude is named.

### Reading

`tests/tools/reads-check.py` counts the calls that every tool makes to read a text. None may read single bytes, except
from the standard input.

It also compares the decoding of texts of every kind with Python's.

### Writing

| Check | What it holds |
|---|---|
| `tests/tools/heldtext-check.py` | a text written from its row has the bytes that the library of `ga68` writes, for every character |
| `tests/tools/cannotwrite-check.py` | a tool that cannot write its text says so: a full device, a limit on a file's size, writes in pieces, interrupted ones |
| `tests/native/wholefile_test.c` | the C block behind it, on what no tool can show |

### Positions

`tests/tools/positions-check.py` holds the table of positions for texts that end in a declaration.

### The text that a message shows

`tests/tools/shown-check.py` puts what a message shows in the place it speaks of, and compiles the program again.
Whoever follows the message gets a program.

It holds the routine text for a jump ([`W-jump`](../diagnostics/runs.md#w-jump)) and the declarations for a source that
is no routine text.

## How the front end grows with a program

`tests/tools/lookupcost-check.py` generates programs of several shapes at two sizes, and bounds how the work grows from
one to the other. A lookup that scans everything fails it; one that follows a chain of its key passes.

The work is [a count](rules.md#count-what-can-be-counted), so the check says the same beside any load.

A new table of the front end gets its shape there. Its key holds everything that one lookup asks, as the word and the
range for a mode indication, and nothing that changes while the table grows.

### What every compilation pays

The passes over the standard prelude have a bound of their own there. A question that a pass asks once too often for every
formula shows in that count and in no output.

## Tables of the front end that are full

`tests/tools/room-check.py` writes programs of every size around the room that a table of the front end has or had. What
does not fit is never dropped without a word: the program means what the language says, or it is refused.

| What is made larger | What is due |
|---|---|
| the steps of one coercion, of every kind | done up to [the limit](../../spec/manifest.md#the-steps-of-a-coercion), refused behind it |
| the names in front of what is called, sliced or selected from | no limit |
| the modes of a union asked for its bounds | no limit |
| the warnings before an error | the error is told, the program refused |

## Questions about a mode

A mode may lead to itself, and it may name another one many times. A question about it (is there a routine in it, how
large is a value) asks its parts, and so on.

Each such routine asks every mode once. `mode_reaches` in `src/sema/modes.a68` is the walk for "is there a ... in it".
What was found is kept for each mode.

An answer "no" that was given while a mode around was still being asked is not kept: another way may lead to a "yes".

### Texts that show a question asked too often

`tests/tools/room-check.py` also writes texts in which a question leads back to itself, or to one part in many ways. Each
comes to its end:

- modes that lead to themselves, used in every way, and unions that contain each other: `E-MODE-2`;
- modes of many levels, each naming the one below twice or eight times, where no value of them is made;
- rowings behind names, which can be done in any order;
- choices inside one another as an operand.

## Values as large as a text can place

`tests/tools/sizes-check.py` works out the sizes and offsets of structures from a mebibyte to two gibibytes and holds the
native text to them: the descriptors, the places in a frame, the fields that are read.

Nothing in its programs copies a value, so the texts are small. A value on the heap takes the pages that are written, a
few of a gibibyte.

It also runs programs just below the limit, and asks every way to a native text for the refusal of what lies above it.

## Limits that end a program

### Recursion and allocation without end

`make check-limits` runs both, on every engine, under a small limit for the stack and for the data. Each must end by
itself, behind what the program had printed.

- The compiled engines and the interactive engine end with status 71 and `F-resource-exhaustion`.
- The reference interpreter does so for a recursion, by its depth of calls. An allocation ends there at the system's
  limit.

It tries the same inside constituents of a parallel clause, inside units of a `DPAR`, and in the system layer
(`tests/native/exhaust_test.c`).

### Where a stack ends

`tests/tools/stackend-check.py` and `tests/native/stackend_test.c` hold

- which faults count as the end of a stack, and which are the system's;
- that a large frame is touched page by page, so that it cannot step over the guard;
- in which tasks the end of a stack is that task's failure, and where it ends the program;
- that the handler allocates nothing.

The programs are in `tests/stackend`.

### The watcher

It is tried on programs that hold memory: one over the limit, one under it, several with the reserve short, and one
whose first process ends and leaves the holder behind. [Memory](rules.md#memory) has its rules.

## Where storage lies

### Memory that is handed out

`tests/native/fresh_test.c` asks the system layer alone:

- the page faults of memory that nobody touches;
- that every block is zero, over all sizes, in one thread and in many;
- what happens when the system refuses to take memory back;
- that the account of the heap is exact.

### Stress

`PA68_GC=stress` collects at every allocation. `PA68_GC=poison` fills what a collection frees and what is given back,
and checks the account. `make check-gc` runs programs with both.

| Program in `tests/gc` | The case |
|---|---|
| `reused.a68` | rows where rows of other sizes lay |
| `locked.a68` | pages that a C function has locked |

### How much a program holds

`tests/tools/heapcost-check.py` bounds page faults and resident sets, also with free storage in pieces. It proves the
collector's own count of its pages first (`tests/native/resident.c`, `tests/native/workers.c`).

## The C of the build

| Check | What it holds |
|---|---|
| `tests/tools/optlevel-check.py` | every unit was compiled at the build's level of optimisation, by its debugging information |
| `tests/tools/upper-check.py` | no function leaves the upper halves of the vector registers in use |
| `tests/tools/baseline-check.py`, `opscan.py` | no instruction beyond the build's level, read in two ways |
| `tests/tools/floor-check.py` | the start check of every program refuses an older processor |

## New rows

- `tests/tools/blankcost-check.py` bounds what it costs to make a row of characters, against one of integers.
- `tests/run/blank_rows.a68` asks for every character, at many lengths.

## Rows at the ends of the integers

### The rules

A dimension with elements has a number of them that is an integer. The bounds of a row without elements may be any
integers. [Rows: bounds and sizes](../cabi/rows.md) has the rules.

### The parts of the runtime

`tests/native/rows_test.c` asks the rules very many questions, against a model in wider integers.
`tests/native/ds_test.c` does so for the data stack.

### Programs with tables

`tests/tools/rows-check.py` runs these on every engine. What a line must yield is worked out from the rules.

An interpreter that PA/68 built is given with `--reference`, not as a further engine: it would try to make the rows that
the rules allow.

| Program in `tests/rows` | What it tries |
|---|---|
| `beyond.a68` | every maker that takes bounds from the program, at and beyond the limits |
| `trims.a68` | every form of trimmer, for names and values |
| `ends.a68` | short rows that end at `max int`, or begin at the least integer |
| `flat.a68` | rows without elements with bounds far apart, through all that programs do to rows |
| `elem.a68` | `ELEM` of bits of every size, inside and outside the width |
| `bytes.a68` | `ELEM` of bytes, and `bytes pack` of texts that are too long |
| `bits.a68` | `bits pack` of every size: how many truth values, and where their row lies |
| `nil.a68` | names that are `NIL`, by what is done with them and by where they come from |

The table of `trims.a68` comes from [the generator](generated.md#trims-and-bounds-of-rows), which also verifies it.

`elem_unchecked.a68`, `bytes_unchecked.a68` and `bits_unchecked.a68` in `tests/run` try the same without the bounds check.

### Our own texts

`tests/tools/lengths-check.py` reads the prelude, the library and the runtime core. It refuses

- a length written as `UPB x - LWB x`;
- a trim of a whole row.

Both go wrong for rows without elements. An exception stands in `tests/tools/lengths-allow.txt` with its reason.

It cannot judge a trim whose bounds are expressions. The programs above are for those.

### The library and C

`tests/lib/flat_rows.a68`, `tests/lib/compiled/flat_rows.a68`, and `flat.a68`, `flat_far.a68`, `ends.a68` and
`ends_far.a68` in `tests/ffi` give such rows to them.

## When a program writes and reads

`make check-writes` looks at programs from outside.

- `tests/tools/writes-check.py` counts the writes into a pipe and onto a terminal, holds the order of several
  descriptors of one file, and sees that a line is there before the program waits for an answer.
- `tests/tools/ends-check.py` ends programs while a worker writes their lines out, and `tests/native/ends_test.c` does so
  with the system layer alone.
- `tests/tools/mended-check.py` asks for the end of a stream again, behind a routine that says it has mended the
  condition.

[When the lines are written](../transput/streams.md#when-the-lines-are-written) has the rules.

## Separate places for one decision

| Decision | Read by |
|---|---|
| which routines need no link to the collector | `tests/tools/frames-check.py`, from the native text |
| which cells of a frame a prologue clears | `tests/tools/clears-check.py`, from the frame maps |
| which pure texts are frozen | `tests/tools/captures-check.py`, from the IR |
| which registers a jump may find in hand | `tests/tools/held-check.py`, from the C text |

Such a tool is a second implementation of the rule. It fails in both directions: where the rule is not applied, and
where it is applied without need.
