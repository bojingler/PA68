# How the library works

For whoever changes a module of the library, adds one, or changes the runtime's vector kernels.

- What the routines do for a program is in [the overview](../libraries.md) and its chapters.
- The modules lie in `rt/lib`. Their texts have the details in comments.

## What a change must keep

### The value

The results of reductions, scans and sorts are defined by [the split of the row](rows.md#the-order-of-a-reduction). A
faster way to work must give the same bits.

### The calls of the program's routine

They are made for the same pairs in the same order. A failure is how a program sees them.

The tasks may change. They show in the task path of a failure and in the time.

### Rows read in place

The parameter `a` of a routine of `PARALLEL` or `ROWS` is used in these ways only:

- it is subscripted;
- it is asked for its bounds;
- it is handed on to a routine that does no more.

Yielding or trimming it would cost every caller a copy (`doc/ir.md`).

### Numbers of elements

- Use `ELEMS`, never the difference of bounds.
- Add nothing to the bounds of a row without elements, and do not trim one.

`tests/tools/lengths-check.py` refuses the forms it can see.

### Small public routines

What a routine declares for its long case is paid at every call. So the way for short rows stands in a routine of its
own.

### Public names

A name that a module publicizes stays for good, with its mode and its meaning. So what only tunes a routine, or serves
the module itself, is not `PUB`.

A new name needs a line in `tests/library.frozen`. `make check-library` refuses

- a name that is gone or has another mode, and one that has no line;
- a name that two modules have, or the standard environment;
- an operator that would hide a standard one inside the access clause;
- a priority or a module that a module publicizes: for these there is no rule.

## Reductions

The sources call the split of a row a *tree*. A node of the tree is a piece of the row, and its two halves are the nodes
below it.

### The three ways

The number of elements decides how the tree is elaborated.

| Elements | The way | Routines |
|---|---|---|
| up to `short_tree` | a recursion; the smallest trees are written out | `tree_real` and its kin |
| more | a loop, without a call for the nodes | `serial_tree_real` and its kin |
| more than the leaf | the two halves are the units of a `DPAR` | `long_tree_real` and its kin |

The recursion exists because the loop's routine has a large frame to clear and two small rows to make.

### The loop over a tree

1. It takes the depth at which the nodes are small enough to be written out as their two halves.
2. The nodes of that depth come from left to right.
3. Their values are put together over a small stack, as a binary counter carries.

Node k is the right half of as many nodes above it as k ends in ones. Which nodes have one element more follows from the
digits of k read backwards. So one loop does both.

### A routine put in place

For a routine given to a reduction or a scan the optimiser makes a copy of the library's routines with that routine in
place (`doc/ir.md`).

Its bound on copies holds for each of them, and the block of a scan is long.

## Scans and sorts

A tree of at most `parallel_leaf` elements is a *block*, which works in rows of its own. The halves of a longer row are
tasks, and their node makes one row of the two, by one worker.

### A scan's block

- It makes all prefixes in one row.
- It takes the smallest nodes from left to right and writes them out.
- It combines a node that is a right half with the last prefix before it, upwards by the counter of the reductions.

### A sort's block

- It sorts the smallest nodes by comparisons that are written out.
- It merges the depths above in passes between two rows that take turns.

A merge takes the right element only where it is less than the left one. The written-out comparisons are the same ones,
because a row with values that are no numbers shows every comparison.

### Very short rows

- A row of no element or of one is made anew.
- A scan of two to four elements has a routine of its own (`scan_few`, `sum_few`).
- A sort of so few goes through the block.

### Where the prefixes stand

The row of a scan's prefixes stands on the data stack while the block calls the program's routine. On the heap it would
be copied when the block yields it.

The price is the depth of a routine that scans rows with itself.

## The constants

No result depends on them. Their values and the reasons stand beside them in `rt/lib/parallel.a68`.

| Name | What it decides |
|---|---|
| `parallel_leaf` (public) | from how many elements a reduction with a routine, a scan and a sort make tasks |
| `reduction_leaf` | the same for `sum_real` and `sum_int` |
| `short_tree` | up to how many elements a reduction is a recursion |
| `kernel_leaf` | from how many elements a leaf of `sum_real` goes to a vector kernel |

### Least values

Each of the first three has a least value, which its comment names, because the loops are written for rows that are not
too short. Below it

- a reduction yields a wrong number and says nothing;
- a scan and a sort fail with `F-bounds`, where a half has one element.

Nothing checks this but the comments.

### Why the sums have a leaf of their own

A task must be worth its making. The cost of an addition is known; the cost of a program's routine is not, so its
reductions make tasks sooner.

The runtime cuts a `DPAR FOR` by what its first iterations cost. For a reduction nothing does that.

## Texts

The routines of `TEXTS` are piece routines with a plain loop, given to a kernel of `KERNELS`.

### Sets of characters

A set and the pairs of `translate` are held as a table for the code points below 256. The others are looked for in the
set itself.

The test for white space in `words` is written out, because a routine called for every character costs more than the
search. It is the same set as `is_space`.

### Results made by tasks

- `split` and `words` find the places with `places_where` and copy the parts in a `DPAR FOR` over the parts.
- `replace_char` and `translate` are a `DPAR FOR` over the characters.
- `text_of_utf8` makes its text in pieces, because reading a character costs more than copying it.

### Results made in one pass

`join`, `replace_text` and `utf8_of` work with one worker. A task cannot write into a row it shares, so tasks would make
the text in pieces and copy it once more. Where a character costs little, that loses time.

`join` and `replace_text` copy a piece shorter than `short` by a loop, because the assignation of a row has a cost that
does not depend on its length.

### Pieces of UTF-8

The three bytes before a byte and the three behind it decide where a character begins. So a piece of a long row finds
its first character by itself.

A character that begins in a piece belongs to it as a whole.

## The runtime's vector kernels

The routines that go over whole rows of plain numbers and characters give the work to the runtime's kernels
(`rt/c/pa68simd.c`).

### What goes to a kernel

| Module | What goes to a kernel |
|---|---|
| `PARALLEL` | the leaves of `sum_real` and `sum_int` |
| `ROWS` | every elementwise operation and conversion |
| `TEXTS` | the pieces of `find_char`, `find_last_char` and `count_char`, but for very short texts |

A computation is offered to a device before it goes to a kernel
([The offer of whole-row work](../vec/offer.md#the-offer-of-whole-row-work)).

### The three forms

The kernels are C texts over vectors, in forms for SSE2, AVX2 and AVX-512. The runtime takes the form of the processor's
level, once a process.

`PA68_ISA` lowers it for a test, down to the level that the build was made for (`doc/options.md`).

These have no vector form:

- the products of integers, each of which is checked by itself;
- the lowest level of a sum in the AVX2 form;
- rows of short reals, for which `ROWS` has no operators;
- the runtime's long copies and fills: wider registers gain nothing there.

### How the modules reach them

The modules apply intrinsics of the standard prelude, `pa68_vec_...` (`rt/prelude/platform.a68`). The compiled engines
call the kernel.

The reference interpreter declines every call and runs the library's own loop. That makes it the judge.

### What a kernel yields

A kernel yields what the loop yields, bit for bit, or declines.

- No multiplication is fused with an addition, and nothing is flushed to zero.
- A scalar is used as it is, with the sign of a zero.
- `ROUND` takes the exact part behind the point and rounds halves away from zero.
- A result is converted only where it lies in the integers.

### Sums in a kernel

- A sum of reals follows the library's tree. The kernel adds the pairs of the lowest level and then adjacent pairs,
  level by level, never across the lanes in the order of the lanes.
- A sum of integers is taken in any order only where no addition can leave the integers. Otherwise it follows the tree
  with every addition checked.

### When a kernel declines

The loop runs in these cases:

- it would fail under the program's checks: a real that is not finite, an integer that leaves the integers;
- the bits might not be the loop's: a value that is no number;
- a conversion has no integer as its result;
- the elements of a row do not lie side by side;
- an operation of `ROWS` on a long row with several workers, where the parallel loop is the better way.

Where a check is off, a wrapped integer and an infinity are results like others, and the kernel takes them.

What a declined call yields is no value, and no engine looks at it.

### A kernel that stops on its way

An elementwise kernel works in chunks. It stops at the first one that the loop must do, and says how far it went.

The loop still runs over the whole row, taking the elements that are done. So a failure names the iteration it would
have named.

### What a kernel may touch

- It calls no compiled code, waits for nothing and takes no lock.
- It reads a row during the call and keeps nothing of it.
- A thread keeps the lowest levels of the last few trees it has worked out. A sum that needs two of them looks up both
  before it makes either, so that one cannot take the place of the other.

### Seeing what was taken

`PA68_VEC_VERBOSE=1` makes a compiled program say at its end how many calls were taken and declined, and in which form.

A call is counted when its form is known, because the variable is read where the first form is chosen. So every entry
asks for the form first, and then notes the call.

## Which files are the library's

Only modules of the library may apply `pa68_vec_...` (`E-FFI-13` elsewhere), because what a kernel yields depends on the
processor, the checks and the workers.

### The rule

A module is the library's if its file lies in the directory `lib` beside the directory of a file of the standard
environment. That `lib` may itself be a link.

### Links

Both files are taken as the system resolves them, links followed.

- A library reached through a link is the library.
- A link inside the library to a file elsewhere is not in it.
- A hard link is a name of its own: inside the library it is the library's, outside it is not.

### Texts that come another way

- An input of a session comes from no file and is never the library's.
- A program read from the standard input is the file that the input is redirected from.
- A module compiled by itself belongs where the file that its interface names lies.
- A file whose path the system cannot name, because it is too long, lies in no library.

## The tables of characters

### Where they come from

`rt/lib/gen_chartables.py` writes `rt/lib/chartables.a68` from the Unicode Character Database (`make chartables`).
`contrib/download_prerequisites` fetches the files.

The data are Unicode's, under the Unicode License V3, whose notice is `rt/lib/UNICODE-LICENSE.txt`.

### How they are held

- Classes are rows of ranges, and simple case mappings are pairs of rows. Full mappings are listed where they differ.
- The rows are lines of text that the module unpacks when it is elaborated. As displays of numbers they would burden the
  compilation of every program that accesses `CHARS`.
- For the first part of the code points `CHARS` makes rows with an element each, so that a character costs one look.
  Beyond, the ranges are halved.

### Which rules they follow

- The classes are those of the Unicode regular-expression report for the C library's names (UTS 18, Annex C).
- `upper` and `lower` are the default case conversions of the Unicode Standard.

### The final sigma

This is the one condition of those conversions that is no matter of a language. A cased letter stands before the sigma
and none behind it, with only characters between that case ignores.

A character that is both cased and ignored is passed over.

## The index of the modules

`rt/lib/modules.index` says which module publicizes which name, for
[the hints](../modules.md#the-hint-for-a-name-that-is-not-declared).

### What it holds

It has a line for each declaration: the module, the kind (`identifier` or `mode`), and the name as messages spell it.
Operators are not in it.

### How it is made

After a change of what a module publicizes, `make libindex` writes it anew.

The generator asks the compiler. It applies every tag and bold word of the modules' texts in a small program, once with
the access clause and once without.

So the index holds what an access clause reveals, and nothing that the standard environment declares already.

### How it is read

A tool reads the index alone for a hint. It never compiles the modules of a directory for one, because it would do so at
every undeclared name.

`make install` puts the index beside the modules.

## What each check holds

### The checks of `make check-lib`

| Check | What it shows |
|---|---|
| `tests/lib/reductions.a68`, `scans.a68`, `sorts.a68` | every short length and some long ones, against the split as a recursion in the test |
| `tests/lib/reduction_trees.a68` | which tree a sum is: for every node of small trees a row that only this node can add up without overflow |
| `tests/lib/told_by_bits.a68` | rows whose rounding tells every wrong tree, and zeros whose signs tell an unstable sort |
| `tests/lib/reduction_order.a68`, `scan_order.a68` | a routine that fails in two places: the first in the order is reported |
| `tests/lib/scan_given.a68` | routines that the optimiser puts in place and routines that it leaves calls |
| `tests/lib/wild_rows.a68` | values that are no numbers, infinities and zeros, where the check of reals is off |
| `tests/lib/compiled` | rows at both ends of the integers, under the overflow check |
| `tests/lib/flat_rows.a68` | every routine with rows without elements, of any bounds |
| `tests/tools/chars-check.py` | every code point of `CHARS`, against the database read by other code, and against Python; it says so when the files are not there |
| `tests/tools/utf8-check.py` | `ENCODINGS` against Python's decoder and encoder |

### What no output shows

`tests/tools/treecost-check.py` and `scancost-check.py`, also in `make check-lib`, hold

- the calls a row makes, and how much a task holds;
- the storage of a scan and a sort;
- the frame that a short row enters, and how deep a recursion through the library goes;
- that row variables are read in place.

### Checks of other targets

| Check | What it shows |
|---|---|
| `make check-simd` | the kernels at every level against the loops, and that a kernel is taken where it should be |
| `tests/tools/liblink-check.py`, in `make check-install` | which files are the library's |
| `make check-generated` | that the index is current |
| `make check-library` | that the names keep their modes, and that no two modules share one |

### Rows that can tell

A test that a result is the same bit for bit needs rows that can tell.

- Small whole numbers have the same sum in any order.
- Many rows of random numbers round alike under two different trees.

`told_by_bits.a68` says how its rows are made.
