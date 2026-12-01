# The extension libraries

Foundation §9.4 introduces extension libraries through the library prelude, separated from the Report
environment and never adding an overload that changes Report-profile operator identification. They live
in `rt/lib/` as modules: `ROWS`, `PARALLEL` and `RANDOM`, and the first modules of the Standard Library
Corpus, `KERNELS`, `TEXTS` and `CHARS` (the library of PA/68 text of our own that offers what the C library offers,
its routines choosing by the size of their arguments how to work). A library is never linked implicitly: a program names the modules it
uses in an `ACCESS` clause, and the compiler finds them by their names (below). Everything they export is
`PURE`, so it is usable inside deterministic bodies.

## How a module is found

A module that a unit accesses and that no unit given to the compiler defines is looked for
(`spec/modules.md` §6; every tool that reads a program does it, the interactive engine at every input).
The module `ROWS` is the file `rows.a68` or `rows.a68.md` (its base name: the indicant in lower case) that
defines it, the first one in these directories:

1. the working directory,
2. the directory of the program,
3. the directories of the options `-I DIR` and `-L DIR`, as they were given,
4. the directories of the environment variable `PA68_LIB`, separated by colons,
5. the library of the installation: the directory `lib` beside the directory of each prelude
   (`rt/lib` beside `rt/prelude/standard.a68`; `share/pa68/lib` beside the standard prelude a tool takes from its
   installation, which is `rt/lib` in a build directory).

```
pa68nc prog.a68 -o prog      # prog.a68: ACCESS ROWS, PARALLEL BEGIN … END
pa68run -I ../mylib prog.a68
```

A file of that name which holds something else is passed over (a program `rows.a68` that accesses `ROWS`
finds the library's). A module found is PA/68 text, like a prelude; the modules it accesses are looked for
in turn. A module is checked like the program: its declarations are no standard facilities, so a pure
routine or a deterministic body applies a variable, routine or operator of a module under the same rules as
one of the program's own (`doc/purity.md`). A module that nobody defines is the error `E-MOD-2`, which lists the directories searched; modules
found that access each other in a cycle are `E-MOD-8`. A module may still be given as a prelude
(`--prelude rt/lib/rows.a68`): what is given is not looked for. Given or found, a module is seen through
access clauses alone: what it publicizes (`PUB`) is visible in the clause behind `ACCESS` and nowhere else,
and what it accesses for itself is not passed on unless its own `ACCESS` says `PUB` (`spec/modules.md` §3.5,
§4.2; until 2026-11-13 a unit saw every declaration of the units before it).

An identifier or a mode indication that is not declared and that a module of the library publicizes is told with
the module (X165): `identifier islower is not declared; the library module CHARS publicizes it (ACCESS CHARS)`, and
where several publicize it, all of them. Nothing is declared by the hint: the program names the module in an access
clause as before. The hint comes from an index beside the modules, `modules.index` in a directory of the search
above: a line a declaration, with the module, the kind (`identifier` or `mode`) and the tag as the messages spell it
(an identifier without its underscores, a bold word in capitals). A module is named only where an access clause
would find it there: its file is in that directory and in none before it on the path (a file of its name before it
that holds something else, which the finder passes over, takes the hint away too). What a module publicizes is
what an access clause reveals of it: its `PUB` declarations, and what `PUB MODULE` and the `PUB` calls of its head
bring, and nothing that the standard environment declares already. Operators are not indexed (the message of an
operator that no declaration applies to, `E-MODE-127`, is about its operands). The index of the library of the
installation, `rt/lib/modules.index`, is written from the compiler's own identification by `rt/lib/gen_index.py`
(`make libindex`: every tag and bold tag of the modules' texts applied in a probe within `ACCESS M` and without it),
`make check-generated` compares it, and `make install` puts it beside the modules. A program read in the Report profile
(`--report`) gets no hint: `ACCESS` is no word of that profile. A directory without an index gives
no hint: what its modules publicize is known only by compiling them, and every text of the working directory and of
the program's directory would be asked at every such error (the front end on the nine modules of the library alone
takes 0.09 s at the bootstrap stage and 0.18 s at stage 1, where reading the index takes nothing to speak of). A
library of one's own gets its hints by an index of the same kind:
`python3 rt/lib/gen_index.py --lex pa68lex --ident pa68ident --out DIR/modules.index DIR`, which reads the `.a68` files
of `DIR` (not `.a68.md` ones), each a module whose text begins with `MODULE`.

## When a module is elaborated

A module is elaborated by the access clause that names it, not before the program (`spec/modules.md` §3.4,
after Lindsey and Boom; since 2026-11-14). `ACCESS A, B BEGIN … END` invokes `A` and then `B`, and before each
the modules that its own text accesses and that are not invoked yet; when the clause between `BEGIN` and `END`
has yielded, the modules are revoked in the inverse order, and a module that has a postlude (`POSTLUDE` before
`FED`) has it elaborated then. A module that no access clause names is never elaborated, though its file was
given.

```
MODULE LOG = DEF print (("log opened", newline)); PUB INT lines := 0
             POSTLUDE print ((whole (lines, 0), " lines", newline)) FED
```

A jump out of an access clause, a jump to `stop` and a failure leave the modules without their postludes. PA/68
adds two ends that do elaborate them: a jump to the label `fin`, anywhere, and `stop` itself in a program whose
text holds the pragmat `PR stop: revoke PR`.

An access clause invokes its modules wherever it stands: in a routine at every call, in a loop at every turn,
and every invocation has storage of its own. `PROC twice = INT: ACCESS COUNTER (bump; bump)` yields 2 at every
call, with a prelude that prints "down" and a postlude that prints "up" you get a bracket around every call,
and in a recursion the brackets lie inside one another. What a module declares belongs to the invocation: a
name or a routine of it cannot be yielded out of the access clause (`F-scope`). The cheap form is still the
access clause around the program: its modules are elaborated once, their storage is laid out for the run and
their routines are called directly, where a module that is invoked anywhere else hands its declarations to
the clause at every invocation. Either way what a module declares has the scope of the invocation, and the
module's names and routines do not leave the clause (`F-scope`). What the implementation cannot do yet: an
access clause that invokes and stands in the text of a constituent of a parallel clause, or directly in a format
text or a bound (`E-MOD-14`; write an access clause around that, or a routine with the clause and call it there;
in a format text or a bound a routine text, a loop or a label between is enough), and a mode of a module whose
bound declares, loops or holds a routine text, applied in the text of another module that is invoked anew
wherever it is accessed. Between two invocations the run watches
the lifetimes: a routine or a name of a module invoked later (the second of one access clause; a module
that accesses another) cannot be kept by a variable of the one invoked before it (`F-scope`). A routine text
that you write in the access clause and hand to the module itself has the lifetime of the newest invocation whose
declarations it applies, when it applies nothing else of your clause: the module may keep it for its postlude.
A module need not be a file. `MODULE Counter = DEF INT n := 0; PUB PROC bump = INT: n +:= 1 FED` may stand
among the declarations of any range: in the program, in a routine, in a loop, in the prelude of another
module. It is seen in that range (also before its text), hides a module of the same name from a file, and
its text may use what the ranges around it declare: a module declared in a routine reads the routine's
parameters. Every access clause of the range invokes it anew. A module may publicize a module (`PUB MODULE
Counter = DEF ... FED` in its prelude): whoever accesses the outer one may access `Counter`, each access
clause invoking it anew inside the outer module's invocation. What is not there yet: a module declared at
the prompt of a session (`E-MOD-15`).
In a session of `pa68i` a module is elaborated when an input first accesses it and stays for the session. Not
there yet either: the module map, interface files and separate compilation.

## The platform record (in the standard prelude)

A routine that decides by the size of its argument how to work (serially, in parallel, past the caches) needs a few
facts about the machine it runs on, at run time: a library is compiled once and runs on more than one machine. The
standard prelude holds them as a value, `pa68_platform`, of the mode

```
MODE Pa68Platform = STRUCT (INT cache_line,              # bytes #
                            [1 : 3] INT cache_size,      # the data or unified cache of level 1, 2, 3 in bytes; 0: none #
                            [1 : 3] INT cache_sharers,   # the processors that share one cache of that level; 0: none #
                            INT processors);             # the processors on line #
```

read from the system by the runtime, once a process, when the prelude asks for it at its elaboration (Linux:
`/sys/devices/system/cpu`; about thirty microseconds of a program's start; `rt/c/pa68platform.c`, X96: until
then the prelude's own text read the files, at eight times the cost), with the values of the generic processor
where a system reports nothing (a line of 64 bytes,
32 KiB and 512 KiB for one processor, no third level, one processor). This is all the tune-in a program does: the
tune file of `pa68tune` is the compiler's, and what cannot be read is measured by the kernel that needs it (the long
copy measures in how many workers it gains from). The routine that reads the record is the runtime's, one for
every engine (the compiled engines and the reference interpreter ask it through the hole `platform item`), so
the engines agree on it and a run sees one record, whatever the system reports later. It is a value of the
prelude (`rt/prelude/platform.a68`): a `PURE` routine and a deterministic body may read
it (`cache_line OF pa68_platform`). The names are the implementation's and no part of the Report's environment; no
result of a program may depend on these values, only its time.

Beside the record the runtime says the processor's vector level (`pa_x_isa_level` in `rt/c/pa68platform.c`, X170):
0 for the x86-64 baseline (SSE2), 1 for x86-64-v2, 2 for x86-64-v3 (AVX2), 3 for x86-64-v4 (AVX-512 F, BW, CD, DQ,
VL), the levels of the x86-64 psABI, each only where `cpuid` announces every feature of the level and the system has
enabled the state of its registers (`xgetbv`'s XCR0: SSE and AVX for 2, the opmask and the upper ZMM registers for
3). It is read once a process; `PA68_ISA` (`sse2`, `sse4`, `avx2`, `avx512`) lowers it for a test and never raises
it. The runtime's vector kernels choose their form by it; the start check of a build (`rt/c/pa68start.c`) takes the
same decision in (`rt/c/pa68isa.h`) and ends a program on a processor below the build's level (`doc/native.md`).

## `ROWS` (`rt/lib/rows.a68`): elementwise operations and scalar broadcasting

| Export | Modes | Meaning |
|---|---|---|
| `+ - * /` | `([] REAL, [] REAL) [] REAL` | elementwise; the result keeps the left operand's bounds |
| `+ - *` | `([] INT, [] INT) [] INT` | elementwise |
| `+ - * /` | `([] REAL, REAL)`, `(REAL, [] REAL)` (no `REAL / [] REAL`) | scalar broadcasting |
| `+ - *` | `([] INT, INT)`, `(INT, [] INT)` (`-` only with the row first) | scalar broadcasting |
| monadic `-`, `ABS` | `[] REAL`, `[] INT` | elementwise |
| `WIDEN`, `ENTIER`, `ROUND` | `[] INT → [] REAL`, `[] REAL → [] INT` | elementwise conversions |

Effects: none beyond the element operations' own (integral overflow under the check, real exceptions).
Failure classes: `bounds` when the right operand is shorter than the left.

## `PARALLEL` (`rt/lib/parallel.a68`): deterministic parallel algorithms

| Export | Modes | Tree |
|---|---|---|
| `map_real`, `map_int`, `map_real_int` | `([] M, PURE PROC (M) N) [] N` | one child per element (`DPAR FOR`) |
| `reduce_real`, `reduce_int` | `([] M, PURE PROC (M, M) M f, M unit) M` | `f` over a balanced binary tree: the range split so that the first (n + 1) OVER 2 of its n elements are on the left, recursively; the unit for an empty row |
| `sum_real`, `sum_int`, and `real_plus`, `real_times`, `real_max`, `real_min`, `int_plus`, `int_max`, `int_min` | | the reductions of the standard operations |
| `parallel_leaf` | `INT` | the number of elements (1024) from which on the halves of a tree are tasks, for a reduction with a routine, a scan and a sort; a performance parameter, no result depends on it |
| `scan_real` | `([] REAL, PURE PROC (REAL, REAL) REAL) [] REAL` | inclusive prefixes over the same tree: the prefixes of each half, those of the right half combined with the last prefix of the left one; a row with the bounds of the row given |
| `prefix_sums` | `([] REAL) [] REAL` | the same with `+` |
| `sort_real`, `sort_int` | `([] M) [] M` | a stable merge sort over the same tree: a merge takes the right element where it is less than the left one; a row with the bounds of the row given |

**Tree parameters** (Foundation §5.12.3 item 7): the shape of every tree is a function of the number of
the operand's elements alone (a row with negative bounds reduces as the same values do at bounds from one;
until X19 the midpoint was `(lo + hi) OVER 2`, which rounds towards zero, and a reduction of a row with
negative bounds never ended). Floating-point reductions therefore yield the tree's association, not the
left-to-right one, and are reproduced bit for bit by every engine at every worker count
(`tests/lib/parallel.a68`, `tests/lib/bounds.a68` and `tests/lib/reductions.a68` compare them with the tree
evaluated by hand). One thing is not part of that promise: the payload of a value that is no number. Where
two such values are added the result has the payload of one of them, by the order of the operands in the
machine's instruction, and through C that order is the C compiler's choice (it has changed with the
library's text before, and does with X85 for some lengths); a program sees a payload through foreign code
only.

**How a reduction is elaborated** (X85). The tree defines the result; how its nodes are taken is the
library's affair, as long as every value is the tree's and the routine is called for the same pairs in the
same order: the left half, the right half, then their node. So a failure is the one that a recursion over
the tree finds first. There are three ways, by the number of elements.

A tree of at most sixteen elements is a recursion with the trees of one to four elements written out in
the library's text (the sums with `+` in place, so that a sum calls nothing but itself), in a routine that
does nothing else. That is how every tree was elaborated until X85: 0.65 calls an element, each with a
frame of 800 bytes that is linked for the collector.

A longer tree is a loop. At any one depth the nodes of the tree have one of two numbers of elements that
differ by one; at the depth where a node has at most sixteen, and eight at the least, the nodes are taken
from left to right, each as its two halves, trees of four to eight elements that are written out (the loop
is for rows of more than sixteen elements and has no other trees). Above that depth the tree is a
full binary one, and the values are put together over a stack that holds one value a level at the most, as
a counter in binary carries: the node with the number k is the right half of as many nodes above it as k
ends in ones. Which nodes have one element more follows from k too: those where the binary digits of k,
read backwards, are a number below the remainder of the division (the left half takes the element that
cannot be halved, at every depth); the step of that reversed counter is the carrying, so one loop does
both. The loop's routine has a frame of 3000 bytes natively (the written-out trees), cleared at every call,
and two small rows to make, sixty nanoseconds before the first element: that is why a short tree does not
go there, and from seventeen elements on the loop is the faster.

And the halves of a tree are the units of a `DPAR` from a number of elements on, and which number depends
on what is known of the cost. Of `sum_real` and `sum_int` it is known: their halves are tasks from more
than 16384 elements on (`reduction_leaf` in the library's text; no public name), so a task has more than
eight thousand elements, for which a sum takes the twenty microseconds that the runtime gives a chunk of a
parallel loop at the least; a `DPAR` costs about a microsecond at one worker and more among many, which a
task of a thousand elements of a sum, two microseconds of work, does not carry. Of a routine nothing is
known (it may cost a thousand additions a call), so a reduction with a routine makes tasks from more than
`parallel_leaf` (1024) elements on, as before X85 and as the scan and the sorts do: with the sums' number a
row of a few thousand elements would be reduced by one worker whatever its routine costs. The three
numbers are performance parameters and change no result. A failure inside a reduction names a place in the
library's text and a path through the library's tasks; those two change with the library, the failure's
class and a place in the program's own routine do not.

What it costs, measured 2026-11-18 over a row of eight million reals natively with the optimiser, each
beside the loop `FOR i TO n DO t +:= a[i] OD` in the same process (nanoseconds an element; the loop takes
2.6 to 2.7 in these processes, at any worker count):

| | 1 worker | 4 | 16 | 64 |
|---|---|---|---|---|
| `sum_real (a)`, until X85 | 7.6 | 2.1 | 0.84 | 0.47 |
| `sum_real (a)` | 2.0 | 0.53 | 0.18 | 0.12 |
| `sum_int (a)`, until X85 | 5.8 | 1.6 | 0.62 | 0.41 |
| `sum_int (a)` | 1.6 | 0.42 | 0.13 | 0.07 |
| `reduce_real (a, real_plus, 0.0)`, until X85 | 11.4 | 3.1 | 1.0 | 0.53 |
| `reduce_real (a, real_plus, 0.0)` | 5.5 | 1.5 | 0.53 | 0.41 |

At one worker, over rows of a hundred thousand to eight million elements, a sum takes 0.76 to 0.91 of
the loop's time, where it took 2.9 to 3.4 (the nodes of a row have eight to sixteen elements, and a
node costs about as much as two elements beside its own, so the rows whose nodes have eight or nine are the
dearest); without the optimiser 0.99 to 1.58 of it (3.3 to 3.5 before), through C
0.37 to 0.59 (1.1 to 2.5 before). A round at 16 workers takes 1.5 ms
(6.7). What is left of a reduction with a routine at one worker is the routine's call for every pair.

Rows of medium length, where the size of a task decides (the same day and engine; the library until X85 and
the one of now in turns, the least time of a round; nanoseconds an element, for the costly routine, 300
square roots, a call):

| until X85 → now | 1 worker | 4 workers | 16 workers |
|---|---|---|---|
| `sum_real (a)`, 2 000 elements | 7.84 → 2.25 | 4.64 → 2.26 | 4.79 → 2.19 |
| `sum_real (a)`, 8 000 elements | 8.13 → 2.21 | 2.38 → 1.73 | 2.82 → 1.80 |
| `sum_real (a)`, 60 000 elements | 6.81 → 1.85 | 2.16 → 0.63 | 1.37 → 0.59 |
| `sum_real (a)`, 1 000 000 elements | 6.60 → 1.85 | 1.89 → 0.50 | 0.65 → 0.19 |
| `sum_int (a)`, 2 000 elements | 4.41 → 1.37 | 2.71 → 1.42 | 2.86 → 1.38 |
| `sum_int (a)`, 8 000 elements | 4.60 → 1.35 | 2.15 → 1.43 | 2.18 → 1.35 |
| `sum_int (a)`, 60 000 elements | 5.01 → 1.49 | 1.75 → 0.54 | 1.12 → 0.50 |
| `sum_int (a)`, 1 000 000 elements | 4.90 → 1.41 | 1.58 → 0.49 | 0.60 → 0.18 |
| `reduce_real` with `x + y`, 2 000 elements | 12.1 → 5.70 | 6.73 → 4.14 | 6.98 → 3.96 |
| `reduce_real` with `x + y`, 8 000 elements | 12.4 → 5.87 | 4.42 → 2.41 | 3.64 → 2.93 |
| `reduce_real` with `x + y`, 60 000 elements | 11.4 → 5.34 | 3.32 → 1.73 | 1.56 → 1.16 |
| `reduce_real` with `x + y`, 1 000 000 elements | 11.2 → 4.98 | 2.72 → 1.37 | 0.86 → 0.50 |
| `reduce_real` with the costly routine, 2 000 elements | 790 → 800 | 406 → 406 | 407 → 408 |
| `reduce_real` with the costly routine, 8 000 elements | 790 → 790 | 202 → 204 | 103 → 104 |
| `reduce_real` with the costly routine, 60 000 elements | 702 → 707 | 228 → 229 | 72.8 → 74.8 |
| `reduce_real` with the costly routine, 1 000 000 elements | 769 → 780 | 201 → 202 | 55.4 → 55.9 |

Over these rows a sum takes 0.26 to 0.73 of the time it took until X85, a reduction with the cheap
routine 0.45 to 0.80, with the costly one 1.00 to 1.03. The task size of a reduction
with a routine is a fixed number; the runtime measures the first turns of a `DPAR FOR` and cuts the rest by
what they cost, a reduction does not (in the roadmap).

Short rows, where a call of the reduction is what counts (the same day; nanoseconds a call at one worker,
natively with the optimiser, the loop of the measuring program around the call included):

| ns a call, elements: | 1 | 2 | 4 | 8 | 12 | 16 | 32 | 64 |
|---|---|---|---|---|---|---|---|---|
| `sum_real (a)`, until X85 | 9.63 | 10.9 | 14.3 | 43.2 | 90.4 | 93.8 | 198 | 395 |
| `sum_real (a)` | 8.02 | 9.61 | 12.1 | 37.5 | 76.9 | 82.3 | 132 | 192 |
| `sum_int (a)`, until X85 | 9.88 | 10.4 | 12.2 | 30.8 | 64.2 | 66.4 | 143 | 293 |
| `sum_int (a)` | 8.18 | 9.10 | 11.3 | 27.7 | 53.7 | 57.6 | 110 | 160 |
| `reduce_real` with `x + y`, until X85 | 10.9 | 15.6 | 26.9 | 67.1 | 132 | 149 | 309 | 640 |
| `reduce_real` with `x + y` | 9.01 | 12.6 | 22.4 | 61.3 | 119 | 133 | 220 | 368 |

Since X90 the optimiser copies the reductions' routines for a routine that is known at the call and puts the routine
in place in the copies (`doc/ir.md`): the lines of `reduce_real` in the three tables above are those of a routine
that is called for every pair, which they still are for a routine variable, for a routine with a row or a
variable of its own, and at the calls of a short row for a routine with a slot (the larger of two). The copies of
the loop of a long row have the routine in place whatever it is and clear more than the loop does (111 cells of
sixteen bytes for 54 with a routine that has a choice); they are entered once for a row of more than sixteen elements and once a
task. With a light routine known at the call (`x + y`), natively with the optimiser:

| a reduction with a routine known at the call | 1 | 2 | 4 | 8 | 16 | 17 | 32 elements, ns a call | 1024 | 8000 | 16 384 | 10^6 | 8 x 10^6 elements, ns an element |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one worker, until X90 | 9.4 | 13.9 | 22.5 | 63.4 | 133 | 171 | 227 | 4.75 | 5.30 | 5.25 | 5.30 | 5.34 |
| one worker | 9.1 | 10.3 | 13.4 | 39.4 | 90.6 | 116 | 134 | 2.05 | 2.40 | 2.52 | 2.70 | 2.69 |
| the operation written into the library in the routine's place | 10.0 | 11.2 | 14.4 | 43.0 | 95.5 | 117 | 137 | 2.02 | 2.49 | 2.63 | 2.77 | 2.87 |
| 4 workers, until X90 | 8.9 | 13.8 | 22.6 | 62.0 | 134 | 158 | 219 | 4.91 | 2.57 | 1.81 | 1.46 | 1.47 |
| 4 workers | 9.0 | 10.3 | 13.4 | 39.1 | 87.2 | 112 | 139 | 2.01 | 1.48 | 1.72 | 0.86 | 0.83 |
| 16 workers, until X90 | 9.0 | 13.8 | 22.4 | 62.0 | 139 | 162 | 225 | 4.89 | 2.79 | 2.60 | 0.55 | 0.45 |
| 16 workers | 9.4 | 10.6 | 13.8 | 40.7 | 86.7 | 112 | 136 | 2.07 | 2.25 | 1.84 | 0.40 | 0.30 |

A row of at most sixteen elements takes 0.81 to 0.93 of the time it took until X85 (the same
recursion in a routine without the tasks, whose frame is smaller), a longer one less; over all these rows
0.49 to 0.93 natively with the optimiser, 0.57 to 0.96 without it, 0.22 to 1.00 through C, and
through C with the optimiser 0.84 to 1.00 up to eight elements and 1.05 to 1.10 for twelve and
sixteen (the C compiler's text of the same recursion; the times of such rows through C move by a fifth with
the place of the program's stack, in either library). A routine that reduces a row of two elements with
itself takes 1376 bytes of stack a level natively with the optimiser (1536 until X85), 1746 without
it (1890), 1264 through C (1297) and 817 through C with the optimiser (848).

`tests/lib/reductions.a68` has every number of elements from 0 to 130 and rows up to forty thousand
against the tree as a recursion written in the test, with operations that show the association (reals whose
magnitudes differ by eighty binary places, a routine that is neither associative nor commutative), the
bits of the results folded into numbers that were worked out apart. Which tree a *sum* is, such values
tell badly: another association of a few reals rounds alike at most rows, and a sum of integers is the
same number in any association. `tests/lib/reduction_trees.a68` tells it with certainty, by overflows: for
every node of the trees of 2 to 40 elements it has a row that only an association with that node can add
up (the node's ends are one and a half times a large power of two and its negative, its neighbours the
power and its negative, so that a part of the node put together with a neighbour is beyond every real and
every integer); `sum_real` under the real check and `sum_int` under the overflow check then end a program
whose tree is another one. `tests/lib/reduction_order.a68` has a routine that fails in two places, and the
failure is the one the recursion finds first. `tests/lib/compiled/reduction_ends.a68` has rows that begin at
the smallest integer and end at the largest, under the overflow check: the loop works out no place outside
its row (on the compiled engines; the reference interpreter of the first stage has no such rows).

**The scan and the sorts** (X89). A scan yields the prefixes of the reduction's tree: the prefixes of a tree
are those of its left half and, for every element of the right half, `f` of the last prefix of the left half
and that element's prefix in the right half. The prefix of an element is therefore
`f (t1, f (t2, ... f (tk, a[p])))` with the last prefixes of the left halves that stand before it on its way
down the tree, and each of them is a call of its own: a scan calls its routine once for every element of every
right half, (n / 2) log n times in all, ten times an element for a million, whatever way the tree is
elaborated. A scan is not a pass. A routine that is not associative shows every bracket; for one that is, the
prefixes are the reductions of the first 1, 2, ... n elements.

The calls come in the order of a recursion over the tree: for the left half, for the right half, then for the
right half's prefixes from left to right. A failure of the routine is the one this order meets first. Above
`parallel_leaf` (1024) elements the halves of a tree are the units of a `DPAR`, so of two halves that fail the
left one's failure is reported, whichever is met sooner by the clock, and the failure names the tasks of the
tree: `main/DPAR[1]/DPAR[2]` is the second quarter of a row of 2049 to 4096 elements. The tasks, their kinds
and their numbers are what they were before X89; the places in the library's text that a path or an overflow
of `prefix_sums` names move with the library. `prefix_sums` is the same tree with `+` in the library's text,
where it called a routine for every pair.

A sort is the merges of the same tree: a merge takes the element of the right half where it is less than the
one of the left half. For numbers that is the row in ascending order, equal elements as they stood (two zeros
of different signs are equal and keep their order), and nothing more can be told: whatever is merged with
what, there is one such row. For a row with values that are no numbers, which only a program without the real
check has, the tree and the merge are the definition: such a value is less than nothing and nothing is less
than it, so where it comes to stand depends on every comparison that is made, and X89 makes the same
comparisons. Nothing that a sort calls can fail, so the tasks of a sort show in the time alone.

Until X89 both were recursions that made rows: a scan a row at every node of its tree and one for every
element, a sort a row at every merge and a descriptor for every element, 116 to 236 bytes of the heap an
element, with a call and a frame of a kilobyte for every node. Now a tree of at most `parallel_leaf` elements
is a *block* that works in rows of its own, 8 bytes an element: the result. A scan's block makes the prefixes
in one row. At the depth where a node has two to four elements the nodes are taken from left to right and
written out (each read from the row given); a node that is a right half is combined, where it stands, with the
last prefix of the left half before it, and so on upwards, by the reversed counter of the reduction's loop
(which nodes have an element more, and how far up a node is a right half, follow from its number). A sort's
block sorts the nodes of two to four elements where it reads them, by the comparisons of their merges written
out, and merges the depths above in passes between two rows that take turns as the source and the target; a
merge holds the two elements it compares and copies the rest of a half when the other is used up. The halves
of a longer tree are tasks as they were, and their node makes one row of the two. A scan of two to four
elements is written out in a routine that does nothing else, and a row of no element or of one is its own scan
and its own sorted row, made anew with its bounds; the public routines are small on purpose (what they
declared for a tree, a short row paid for). And because no routine of the four yields or trims the row it is
given any more, a row variable is read where it stands (X83) and not copied for the call.

A routine that scans a row with itself, as a recursion that uses the library on short rows of its own does,
stands on the library's frames at every level. For rows of two to four elements that is the routine of the
short rows: 1986 bytes of stack a level for a row of two natively without the optimiser (2418 until X89), 928
and 1441 through C with and without the optimiser (1264 and 1954), and natively with the optimiser 1794, which
is the one place where the library until X89 takes a little less since X90 (1763; 2033 before X90): the
optimiser copies its tree for the routine and puts the routine in place, one frame a level, where the routine
of the short rows is not copied for a routine with a row of its own and the public routine, put in place in
its caller, makes that frame 256 bytes larger than the old one did. For a row of four it is 1906 (3489, the
call in the last pair). A longer row stands on the block's frame, the same for every length and for every call
of the tree: 4070 bytes a level natively with the optimiser, 4917 without it, 2529 and 3172 through C. Until
X89 it was a frame for every depth of the tree above the call: 2144 bytes for a call at the top of the tree,
whatever the length (2544 without the optimiser, 1344 and 1986 through C), and for the call in the last pair
3489 with five elements, 6181 with sixteen and 8876 with a hundred. So where the machine stack is the limit, a
recursion through a call two depths or more below the top of its tree goes deeper than it did, one through a
call next to the top a little less deep (3489 bytes a level then, 4070 now), and one through a call at the top
of a tree of five or more elements half as deep.

The machine stack is one limit and the data stack the other, and there X89 has a price. A level holds the row
that the routine scans and, for a row of more than four elements, the row of the block's prefixes while the
block calls the routine; until X89 the prefixes were rows of the heap, and a level held the one row. The data
stack of a thread is 1 GiB whatever the machine stack is. So with a machine stack of gigabytes (the checks run
under 8 GiB; a shell gives a program 8 MiB) a routine that scans a row of a hundred elements or more with
itself goes about half as deep as it did (0.63 of the depth with a hundred elements under 8 GiB, a half with
1024 from 2 GiB on), and a program that ended there before X89 fails with `F-resource-exhaustion` now. The
greatest depth natively with the optimiser under three machine stacks, with the first call of the scan going
down, the lowest of the tree (a star where the data stack was the limit):

| elements | 64 MiB: until X89 | now | 1 GiB: until X89 | now | 8 GiB: until X89 | now |
|---|---|---|---|---|---|---|
| 2 | 31 970 | 36 120 | 511 764 | 578 170 | 4 093 774 | 4 625 020 |
| 16 | 10 943 | 16 680 | 175 096 | 267 136 | 1 400 430 | 1 675 819 * |
| 100 | 6 595 | 16 680 | 105 517 | 267 136 | 843 793 | 532 271 * |
| 1024 | 4 725 | 16 680 | 75 609 | 63 647 * | 128 222 * | 63 647 * |

The row of the prefixes cannot stand elsewhere for nothing: made on the heap it would be copied when the block
yields it (the value of a name is a snapshot of its row: 16 bytes of the heap an element a call where there
are 8, measured), and every scan would pay that. It stays (in the roadmap).

What it costs, measured 2026-11-18 natively with the optimiser, the library until X89 and the one of now in
turns in one table, the least time of a round (nanoseconds an element; the scan's routine is the program's
`x + y`, which the optimiser puts in place in copies of the scan's routines of either library since X90; the
rows are numbers of a generator; the plain loop of running sums into a row takes 4.1 to 4.3 from a hundred
elements on):

| ns an element, 1 worker; until X89 → now | `prefix_sums (a)` | `scan_real` with `x + y` | `sort_real (a)` | `sort_int (k)` |
|---|---|---|---|---|
| 1 element | 80.8 → 19.8 | 86.8 → 20.8 | 44.3 → 17.7 | 43.0 → 17.2 |
| 2 elements | 112 → 26.3 | 121 → 27.2 | 75.5 → 55.9 | 72.4 → 54.8 |
| 4 elements | 132 → 15.6 | 133 → 15.5 | 93.2 → 39.6 | 91.2 → 40.2 |
| 8 elements | 145 → 23.3 | 143 → 23.2 | 104 → 32.1 | 105 → 32.1 |
| 16 elements | 152 → 18.2 | 152 → 18.3 | 117 → 28.0 | 115 → 27.6 |
| 100 elements | 172 → 13.4 | 169 → 13.4 | 144 → 26.1 | 133 → 24.8 |
| 1000 elements | 174 → 16.2 | 176 → 17.0 | 185 → 48.8 | 177 → 43.9 |
| 1024 elements | 200 → 20.5 | 186 → 18.8 | 200 → 58.2 | 180 → 51.7 |
| 1025 elements | 191 → 23.8 | 180 → 23.1 | 189 → 56.1 | 197 → 52.5 |
| 10 000 elements | 154 → 24.5 | 158 → 23.5 | 228 → 111 | 215 → 96.9 |
| 100 000 elements | 163 → 30.0 | 161 → 29.9 | 264 → 144 | 249 → 121 |
| 1 000 000 elements | 165 → 34.4 | 165 → 35.7 | 291 → 169 | 268 → 143 |

With tasks, at 4 and 16 workers:

| ns an element, 4 workers; until X89 → now | `prefix_sums (a)` | `scan_real` with `x + y` | `sort_real (a)` | `sort_int (k)` |
|---|---|---|---|---|
| 1025 elements | 138 → 18.4 | 139 → 17.0 | 124 → 34.4 | 116 → 31.9 |
| 10 000 elements | 107 → 19.5 | 96.0 → 17.7 | 101 → 41.8 | 127 → 45.9 |
| 100 000 elements | 99.3 → 20.1 | 79.3 → 14.1 | 91.0 → 53.4 | 101 → 50.4 |
| 1 000 000 elements | 84.4 → 20.4 | 66.8 → 15.8 | 103 → 56.5 | 92.2 → 47.6 |

| ns an element, 16 workers; until X89 → now | `prefix_sums (a)` | `scan_real` with `x + y` | `sort_real (a)` | `sort_int (k)` |
|---|---|---|---|---|
| 1025 elements | 135 → 15.6 | 145 → 16.2 | 123 → 32.3 | 123 → 30.2 |
| 10 000 elements | 132 → 20.8 | 94.2 → 18.4 | 77.1 → 29.6 | 93.4 → 34.1 |
| 100 000 elements | 100 → 20.8 | 71.9 → 14.3 | 78.2 → 32.6 | 74.5 → 27.5 |
| 1 000 000 elements | 73.5 → 18.1 | 60.2 → 12.9 | 56.2 → 31.0 | 57.0 → 27.9 |

And a call over a short row (nanoseconds a call at one worker, the loop of the measuring program around the
call included):

| ns a call, elements: | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 12 | 16 | 32 | 64 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `prefix_sums (a)`, until X89 | 86.2 | 187 | 314 | 460 | 559 | 688 | 811 | 909 | 1446 | 1925 | 3939 | 8274 |
| `prefix_sums (a)` | 19.5 | 48.8 | 51.8 | 55.5 | 123 | 129 | 138 | 162 | 180 | 247 | 458 | 895 |
| `scan_real` with `x + y`, until X89 | 65.8 | 183 | 314 | 460 | 557 | 691 | 804 | 923 | 1443 | 1907 | 4021 | 8191 |
| `scan_real` with `x + y` | 15.8 | 48.8 | 49.8 | 67.2 | 135 | 136 | 135 | 165 | 189 | 250 | 455 | 891 |
| `sort_real (a)`, until X89 | 37.7 | 132 | 221 | 313 | 420 | 530 | 620 | 716 | 1175 | 1602 | 3482 | 7248 |
| `sort_real (a)` | 14.7 | 97.7 | 101 | 139 | 146 | 151 | 162 | 225 | 260 | 391 | 823 | 1566 |
| `sort_int (k)`, until X89 | 38.3 | 129 | 240 | 315 | 409 | 530 | 613 | 701 | 1145 | 1561 | 3343 | 6975 |
| `sort_int (k)` | 14.9 | 98.0 | 105 | 139 | 147 | 150 | 170 | 217 | 255 | 389 | 774 | 1585 |

Over all these rows `prefix_sums` takes 0.08 to 0.25 of the time it took, a scan with a routine 0.08 to 0.34,
`sort_real` 0.18 to 0.74 and `sort_int` 0.18 to 0.76; natively without the optimiser 0.11 to 0.41, 0.15 to
0.45, 0.40 to 0.95 and 0.39 to 0.93, through C 0.09 to 0.43, 0.12 to 0.47, 0.21 to 0.86 and 0.19 to 0.87,
through C with the optimiser 0.06 to 0.27, 0.06 to 0.27, 0.14 to 0.71 and 0.14 to 0.70. A row of one element
takes 19.5 ns where it took 86.2 (a scan) and 14.7 where it took 37.7 (a sort): no tree, and no copy of the
row for the call.

All these rows are row variables, which the library until X89 had copied for every call, and for the shortest
rows that copy is what was gained. A row that is a value was never copied, and its short ends are other
(measured by the review of X89, nanoseconds a call, the library before and the new one in turns): a sort of
one element takes 15.2 for 8.5 through C with the optimiser and 27.1 for 23.3 without it, a sort of two 71.6
for 67.1 and 105.3 for 95.1 (`sort_int` alike); natively with the optimiser 0.68 and 0.96 of the time before,
without it 1.04 and 1.02; from three elements on every way of compiling takes three quarters or less. One
element: the row is made anew, 32 bytes, where the routine until X89 yielded the row it was given, and a
routine that may yield the row it is given cannot be lent a variable. Two elements: a sort of two to four goes
through the block, whose frame and three rows are made for two elements as for a thousand, where a scan of so
few has a routine of its own; with the two written out in a routine a sort of two takes 36 ns through C with
the optimiser (tried on a copy; in the roadmap).

A routine that is known at the call of `scan_real` stands in place since X90 where it is a simple one (no
range, no name of its own; `doc/ir.md`): the optimiser copies `scan_few`, `scan_tree` and `scan_block` for it,
as it copies the reductions' routines, and the lines of `scan_real` above are such copies. Under the compiler
before X90, which calls the routine for every element of every right half, the same library takes, in a table
of the two, 56.4 ns an element for a million elements at one worker where it takes 30.1 with the routine in
place, 22.4 and 13.5 for a thousand (0.53 to 1.01 of the time over rows of 1 to a million elements at 1, 4 and
16 workers; the machine was shared while the tables were measured, and two tables of one thing differ by a
tenth). The block weighs 300 instructions, so four routines of one compilation get a copy of it and a fifth is
called in it (`--explain-opt` names the call); a routine with a row or a variable of its own, a routine
variable and a routine with a frozen environment are calls as before. A copy has the frame of its routine and
the places of the routine given, once for every place the routine stands in (five in `scan_few`, one in
`scan_tree`, six in the block): with `x + y` the copies of `scan_few`, `scan_tree` and `scan_block` have
frames of 752, 960 and 1840 bytes natively, those of the routines themselves; with a polynomial of sixteen
operations 1792, 1168 and 3088, which is 208 bytes a place (measured by the review of X89), and a scan with it
still takes 0.19 to 0.32 of the time before.

What the time of a block is made of, so that nobody looks for it again (measured on the forms that were
tried): an addition, the library's own or that of a routine in place, for every element of every right half,
2.4 ns each in the library's loop (the checks of a subscript and the real check; five of them an element for a
thousand elements; a routine that is called takes its call besides), and ten to twelve nanoseconds for a node
of two to four elements (the counter, the loop that combines upwards), which is why a row of 1024 elements,
whose nodes have two, takes more an element than one of a thousand, whose nodes have three and four. A step of
a merge takes five to eight nanoseconds (a comparison that is not predicted, two subscripts), ten depths of
them for a thousand elements. Above the blocks every depth of tasks makes a row and copies one, and the top
merges of a sort are serial at any number of workers.

The number from which the halves are tasks was measured on both of its sides, at 1, 4 and 16 workers, for
`prefix_sums`, for a scan with the program's `x + y` and for the sorts, beside copies of the library that
differ in that number alone (natively with the optimiser; a copy's time as a part of the library's), and stays
`parallel_leaf` for all. With tasks from 2048 elements on `prefix_sums` takes 0.97 to 1.28 for rows of 1025 to
2048 elements at 4 and 16 workers (the two tasks it does not make there), 0.90 to 1.02 at one worker for the
rows of more than 1024, and 0.79 to 1.03 at 16 workers for rows of more than eight thousand; from 4096 on 0.95
to 1.36 (1025 to 4096 elements), 0.72 to 0.97 and 0.69 to 0.84. A scan with the routine in place the same way:
0.95 to 1.32, 0.90 to 1.04 and 0.76 to 0.92 with tasks from 2048 elements on, 0.99 to 1.36, 0.83 to 0.98 and
0.71 to 0.87 from 4096 on. A sort with tasks from 512 elements on takes 0.58 to 0.80 for rows of 513 to 1024
elements at 4 and 16 workers, 0.97 to 1.06 at one worker for rows of more than 512, and 0.98 to 1.15 at 4 and
16 workers for rows of a hundred thousand and a million; from 256 on 0.56 to 1.27 (257 to 1024 elements), 0.96
to 1.20 and 1.05 to 1.19; from 4096 on 1.59 to 2.67 for rows of 1025 to 4096 elements at 4 and 16 workers,
0.98 to 1.06 at one and 0.93 to 1.06 for the long rows. No number is the better one for every row and every
number of workers: a smaller one gives the rows just above it to several workers and takes from every longer
row at one, a larger one the other way round, and times of rows with a few tasks move by a tenth from one
table to the next. What the routine of a scan costs the library does not know (a routine that is called, or a
heavier one, pays for a task sooner than an addition in place). The one number that all three have keeps the
tasks of a failure what they were. It is no smaller than 15: the halves of a tree of more elements go to the
serial parts, and the loop of a reduction with a routine is written for eight elements or more (below that it
yields wrong numbers without a word, in the library before X89 as now), a block of a scan or a sort for two or
more (a half of one element is `F-bounds` there). Nothing checks the number; the comment beside it says so.

`tests/lib/scans.a68` has every number of elements from 1 to 100 and rows of 1000, 1024 and 1025 against the
tree as a recursion written in the test, with routines that show every bracket (reals whose magnitudes differ
by eighty binary places, a routine that is neither associative nor commutative, one whose values are whole
numbers), and 96 rows of four elements, every prefix folded into numbers that were worked out apart;
`tests/lib/sorts.a68` the same lengths in order, against a sort by insertion and the same model, with zeros of
both signs for the stability of the passes' merges; `tests/lib/wild_rows.a68` rows with the value that is no
number, infinities, the largest real and both zeros where the real check is off, and every row of two to four
elements of five values (the trees that are written out, where the stability of their comparisons shows in the
zeros), against the merges of the tree written in another language; `tests/lib/scan_order.a68` a routine that
fails in two places, of which the recursion meets one first; `tests/lib/scan_given.a68` eight routines known
at the call over rows of 1 to 5000 elements, those the optimiser puts in place in copies and those it leaves
calls, the same numbers with and without it; `tests/lib/told_by_bits.a68` what only the bits of a result tell.
The sums of another tree are the same numbers but for their rounding, and rows of random numbers tell a single
wrong node one time in three (a block of five to eight elements summed from left to right passed every other
test here: the review of X89). Its rows are made by rule: 2 ** 53, behind which a 1 is lost, at every third to
sixth place among ones, twos and threes, rows that are nothing but at their right end, and a row of 53 random
places, ten kinds at every number of elements from 1 to 48 and four at 1000, 1023, 1024, 1025 and 2049, each
summed as a variable and as a value and scanned with a routine that adds, against the recursion in the test
and numbers worked out apart. A count made apart from the test, with the rows made again, says that they tell
each of 36 wrong trees at every length at which it is another tree (786 of 786: the sums from left to right,
the smaller half on the left, parts of up to 4, 8, 16 and 32 elements summed serially, a half an element
shorter or longer in the nodes of every size from 4 to 16 and at the top, the first and the last node of four
summed serially) and every single node of the trees of 3 to 48 elements in three wrong forms (1511 of 1511).
The same test has the stability of a sort where only the zeros show it, under the real check, the sign read by
`ARG`: every row of two to four elements of -1, -0, +0 and 1 and every four of them before three greater
numbers (the tree of seven has the node of four), every row of five to eight zeros, and 1025 and 2049 zeros,
which come out as they stood; `tests/lib/compiled/scan_sort_ends.a68` rows at both ends of the integers under
the overflow check and rows of up to 20000 elements. `tests/tools/scancost-check.py` (in `make check-lib`) has
what no output shows. On the reference interpreter's trace the calls a row makes more than a row of one
element are one for a scan of two to four elements and two for a longer row whatever its length (the tree's
routine and the block's), the routine's own for a scan (4932 for a thousand elements), and a pass of merges a
depth for a sort (8 for a thousand). By the collector's report 200 calls over a thousand elements allocate at
most 12 bytes an element a call (8; 212 and 116 until X89; a copy of the row for the call would make it 16)
and 40 calls over five thousand, with their tasks, at most 60 (39; 236 and 140). By the pool's report the
tasks are one for every 256 to 512 elements, as before. The effects pass says of the four calls that the row
is lent. A routine that scans a row of two elements with itself ends 32000 levels deep natively and 40000
through C under a stack of 64 MiB, which holds that with the routine of the short rows and not with the
block's frame on the way; one that scans a row of 16 elements ends 14000 levels deep natively and 18000
through C there (the block's one frame; the recursion until X89 held 10943 and 11699), and one that scans a
row of 1024 elements 56000 levels deep natively under a stack of 1 GiB, where the data stack is the limit and
a level holds two rows: a third would end it at 42000. And two programs fail on purpose, because a failure is
the one thing through which a program sees the order of a scan's calls and the tasks they are made in: one
marks two calls of the tree, each way round, for 390 pairs of calls over rows of 2 to 100 elements (every two
calls that follow each other among them), and the failure reported must be the one of the earlier call in the
order that the tool writes down for itself; the other fails in a row of 5000 elements in a part that one task
scans, where the halves of 1250 elements are put together, and by an overflow of `prefix_sums`, and the task
named is the tree's on the reference interpreter, natively at one and four workers and through C at 128.

No output shows the cost, and a time shows it badly on a machine that does other things:
`tests/tools/treecost-check.py` (in `make check-lib`) counts and reads. On the reference interpreter's trace
the calls a row makes more than a row of one element are those of the three ways and no other: none up to
four elements, two for every node of the recursion up to sixteen, two from seventeen on whatever the length
(a sum makes the same number over 9000 elements as over 17), and with a routine the routine's, one for
every further element; a sum takes at most 60 instructions there for a further element (51 now; 69 if the
nodes that are elaborated in place had at most eight elements, which is the same tree and a fifth more time
for the rows whose nodes then have four or five). Natively with four workers the pool's report says how
many tasks ten reductions over a million elements queued, and that says what a task holds: a sum queues at
most a task for every 4096 elements and at least one for every 8192 (one for every 7937: tasks of 8193 to
16384 elements; one for every 489 until X85), a reduction with a routine at most one for every 256 and at
least one for every 512 (one for every 489: tasks of 513 to 1024 elements, as until X85). In the native
text the routine that a short row enters has a frame of at most 816 bytes, what it had until X85, and no
string store in its prologue (with the tasks in that routine the native emitter of that day cleared the frame by
one, and a row of one element took twice its time; since X95 a prologue has one only for a run of four
kilobytes, and a copy of that routine must clear no more cells than the routine does). And `tests/tools/treedeep.a68`, a routine that reduces a
row of two elements with itself, ends 40000 levels deep natively and 45000 through C under a stack of
64 MiB, which holds that with the frames of a short row and not with a frame as large as the loop's on the
way.

## `KERNELS` (`rt/lib/kernels.a68`): searching, counting and listing over a range of indices

The routines that work on long rows are few kernels in many clothes. A kernel knows nothing of the row or its
mode: its caller gives it a *piece routine*, which answers for one piece of the index range with a plain loop
over the elements, and the kernel decides by the size of the range how to work. A short range is one call of
the piece routine, where the caller stands; a long one is cut into leaves that tasks take (`DPAR FOR`, which
sizes its chunks by what a leaf costs).

| Export | Mode | Yields |
|---|---|---|
| `first_where` | `(INT lo, hi, leaf, PURE PROC (INT, INT) INT first_in) INT` | the least index in `lo .. hi` that `first_in` finds, `hi + 1` for none; `first_in (l, h)` yields the least index in `l .. h` at which the caller's condition holds, any index above `h` for none |
| `last_where` | the same with `last_in` | the greatest such index, `lo - 1` for none; `last_in (l, h)` yields the greatest in `l .. h`, any index below `l` for none |
| `count_where` | the same with `count_in` | the sum of what `count_in (l, h)` yields for the pieces: for how many indices the condition holds |
| `places_where` | `(INT lo, hi, leaf, PURE PROC (INT, INT) [] INT places_in) [] INT` | every index in `lo .. hi` that `places_in` finds, ascending, as a row from one on; `places_in (l, h)` yields the indices in `l .. h` at which the condition holds, ascending |
| `leaf_of` | `(INT element_bytes) INT` | the indices a piece routine takes at once: half the first-level cache of the machine (`pa68_platform`) in elements of that size, 256 at the least |

The results are indices and counts, which do not depend on how a range is cut: the leaf is a matter of time
alone, so it may come from the platform record. A search must not look at the whole range when the answer is
near its start, and tasks cannot tell each other that one has found it; so `first_where` takes the range in
blocks, a first leaf in place and then each time a block as long as all that has been looked at, cut into
leaves that are searched at once. With the answer at the p-th index fewer than 2 p + leaf indices are looked
at, however long the range (`tests/lib/kernels.a68` gives the kernels piece routines that fail when they are
asked beyond that). `last_where` is its mirror image; `count_where` and `places_where` cut the whole range at
once. The leaves of `places_where` yield rows of different lengths (a `DPAR FOR` whose bodies yield rows), which
are put one behind the other in the order of the leaves: the row yielded depends on the row searched and not
on the cut.

## `TEXTS` (`rt/lib/texts.a68`): searching, counting, comparing, cutting and making texts

A text is a row of characters, each a code point: a `STRING`, a row of fixed bounds, a trim of either. An index
yielded is an index of the text given, in its own bounds; `LWB s - 1` says that there is none (0 for a text
whose bounds begin at one). A row without elements is one whatever its bounds (a text from `max int` down to
`- max int` is the empty text: the difference of its bounds is no integer): every routine of the library counts by
`ELEMS`, adds nothing to the bounds of a row that has no elements and does not trim it (X86;
`tests/lib/flat_rows.a68` gives every routine such rows, under the overflow check).

| Export | C library | Yields |
|---|---|---|
| `find_char (s, c)`, `find_last_char (s, c)` | `memchr`, `strchr`; `memrchr`, `strrchr` | the least, the greatest index at which `c` stands |
| `count_char (s, c)` | | how often `c` stands in `s` |
| `find_in_set (s, set)`, `find_not_in_set (s, set)` | `strpbrk`, `strcspn`; `strspn` | the least index at which a character of the set stands, or one that is not of it; a set is a text |
| `find_text (s, t)`, `find_last_text (s, t)` | `strstr`, `memmem` | the least, the greatest index from which on `t` stands in `s`; an empty `t` stands at `LWB s` and at `UPB s + 1` |
| `count_text (s, t)` | | at how many indices `t` begins (occurrences that overlap are counted each) |
| `first_difference (a, b)` | | where two texts first differ, counted from one: 0 for the same text; one more than the shorter text when it is the beginning of the longer |
| `compare (a, b)` | `memcmp`, `strcmp` | -1, 0 or 1: the order by code points, a shorter text before a longer one that begins with it |

All are `PURE` and usable in deterministic bodies. Each is a piece routine with a plain loop, given to a
kernel; a set's characters below 256 are held as a table, so a common set costs one look a character.
`find_text` tries every index at which the text may begin (a character compared first): its worst case is the
product of the two lengths, as for a plain search; the patterns of a later module compile to automata.

A text taken from a variable is a value from the call on, as any row passed to a routine is, and the engines
make that true by copying it: a search of a long text in a variable costs a copy of the text first. Who
searches one long text many times holds it as a value (`[] CHAR t = text`) and passes that. Passing the
variable's own storage where nothing could tell the difference was built and withdrawn again (X25, in the
ROADMAP's next items).

Ten calls over a text of 64 million characters with the answer at its end, seconds, beside other load on the
machine (2026-11-11; the text held as a value; one worker runs the piece routine as the plain loop does):

| Routine | plain loop | 1 worker | 4 | 16 | 64 |
|---|---|---|---|---|---|
| `find_char` | 1.12 | 1.40 | 0.37 | 0.12 | 0.07 |
| `find_text`, six characters | | 1.42 | 0.36 | 0.12 | 0.07 |
| `find_in_set`, four characters | | 1.92 | 0.50 | 0.16 | 0.07 |
| `count_char` | | 1.20 | 0.32 | 0.10 | 0.04 |
| `find_char`, the text in a variable (copied at every call) | | 1.95 | 0.81 | 0.54 | 0.50 |

`tests/lib/texts.a68` checks every routine against a plain loop written in the test: short texts in every
combination, texts whose bounds do not begin at one, sets with characters beyond the table, a text held by
a variable that changes between the calls, and a text of 40 000 characters with what is looked for at its
first place, where leaves of a search end and begin, at its end and nowhere. Three defects put into the
kernels (a later hit taken for the first, a piece one index short, a piece left out of a count) fail both
tests.

### Texts made of texts

What the C library has as `strtok`, `strsep` and `strcat`, and what it leaves to its caller: lines, words,
replacing, translating. A result has its bounds from one on.

| Export | C library | Yields |
|---|---|---|
| `places_of_char (s, c)`, `places_of_text (s, t)` | | every index at which `c` stands, or from which on `t` stands (occurrences that overlap are listed each), ascending |
| `split (s, sep)` | `strtok`, `strsep` | the texts between the characters `sep`: one more than `sep` stands in `s`, empty ones where two stand side by side or at an end |
| `split_text (s, sep)` | | the same for a text `sep`, its occurrences taken from left to right; an empty `sep` cuts nowhere |
| `lines (s)` | | the texts that end with a newline (code 10), without it, and what stands after the last one, if anything does; an empty text has no line |
| `words (s)` | | the longest stretches without white space: the property White_Space of the Unicode Character Database, 25 code points, written out in the module (the same set as `is_space` of `CHARS`, which the check of that module compares for every code point) |
| `join (parts, sep)` | `strcat` for many | the parts one behind the other, `sep` between each two |
| `replace_char (s, old, new)` | | `s` with every character `old` made `new` |
| `replace_text (s, old, new)` | | `s` with every occurrence of the text `old` made `new`, the occurrences taken from left to right; an empty `old` changes nothing |
| `translate (s, from, to)` | `toupper`, `tolower` for two fixed tables; `tr` | `s` with every character that stands in `from` made the character at the same place of `to`; the first place counts, a character without a place in `to` stays |

How they work, which decides what they cost. The places at which a text is cut come from `places_where`. The
parts are copied by a `DPAR FOR` over the parts, which takes many short parts together. A text made character
by character (`replace_char`, `translate`) is a `DPAR FOR` over its characters with the rule in place: one pass,
each character put where it belongs (`translate` holds the characters below 256 as a table, as the sets do).
`words` finds the beginnings and the ends of the words by two passes of the kernel; its test for white space
is written out where it is used, because a routine called for every character costs more than the search.
`join` and `replace_text` make their result in one pass by the worker that calls (the occurrences of
`replace_text` are found by the kernel first): several tasks cannot put characters into one result, since a task
writes to nothing it shares. Making the result in leaves by tasks and copying the leaves behind each other
was built and measured: it takes the memory twice, and getting the memory from the system is what a long
result costs (a row of 128 MB takes 0.11 s before a character is copied), so it was slower with one worker
and no faster with many. A piece shorter than 24 characters is copied by a loop: the assignation of a row
costs 75 ns whatever its length, which is what the loop takes for about that many.

A text of 32 million characters (words of five letters, a newline in the place of every eighth blank), held
as a value; seconds, the program that only makes the text taken off (0.33 s; the least of three runs each,
2026-11-12, so a hundredth is the resolution):

| Routine | 1 worker | 4 | 16 | 64 |
|---|---|---|---|---|
| `places_of_char`, 4.7 million places | 0.23 | 0.08 | 0.06 | 0.04 |
| `split` at the newlines, 667 thousand parts | 0.19 | 0.06 | 0.03 | 0.02 |
| `lines` | 0.19 | 0.05 | 0.03 | 0.01 |
| `words`, 5.3 million | 0.75 | 0.33 | 0.22 | 0.22 |
| `replace_char` | 0.09 | 0.02 | 0.01 | 0.01 |
| `translate`, three characters | 0.10 | 0.02 | 0.01 | under 0.01 |
| `replace_text`, 3.9 million occurrences of two characters made three | 0.58 | 0.37 | 0.32 | 0.33 |
| `join` of the 667 thousand lines | 0.13 | 0.12 | 0.12 | 0.12 |
| a plain loop that counts the words | 0.10 | | | |
| a plain loop that makes the text of `replace_char` | 0.21 | | | |

`words` is held by its five million parts, each a row of its own to get; `replace_text` and `join` by the one
row of their result.

`tests/lib/pieces.a68` checks every routine against a plain loop written in the test: every text of up to four
characters over a letter, a separator, a blank and a newline, texts that overlap themselves, texts whose bounds
do not begin at one, characters beyond the table, and a text of 14 000 characters with separators where leaves
meet and at its ends (the reference engine at its first stage keeps a kilobyte for every turn of a loop, so
the text is no longer than tasks need). Sixteen defects put into copies of the two modules, one at a time
(leaves stitched in the wrong order, the last index of a leaf not looked at, a word cut where two leaves meet,
a part that begins at its separator, occurrences that overlap all taken, a part of `join` without its
separator, the end of a replaced text lost, and others), all fail the test.

## `CHARS` (`rt/lib/chars.a68`): the classes of characters and their case

What the C library has in `ctype.h` and `wctype.h`, for every code point: a character is a code point, so the
routines know all of Unicode. `unicode_version` names the version of the Unicode Character Database they are
of (18.0.0).

| Export | C library | Yields |
|---|---|---|
| `is_alpha`, `is_lower`, `is_upper` `(CHAR c) BOOL` | `iswalpha`, `iswlower`, `iswupper` | the properties Alphabetic, Lowercase, Uppercase |
| `is_digit`, `is_xdigit`, `is_alnum` | `iswdigit`, `iswxdigit`, `iswalnum` | a decimal number of any script; that or a hexadecimal digit; alpha or digit |
| `is_space`, `is_blank` | `iswspace`, `iswblank` | the property White_Space; a space separator or the tabulation |
| `is_punct`, `is_cntrl` | `iswpunct`, `iswcntrl` | punctuation (no symbols); a control |
| `is_graph`, `is_print` | `iswgraph`, `iswprint` | assigned and neither space, control nor surrogate; graph or blank, no control |
| `to_upper`, `to_lower` `(CHAR c) CHAR` | `towupper`, `towlower` | the simple case mapping, a character for a character |
| `upper`, `lower` `([] CHAR s) STRING` | | the full case mapping of a text: a character may become several, and the capital sigma becomes the final sigma where it ends a word |

The classes are those the Unicode regular-expression report gives the C library's names (UTS #18, Annex C, the
standard column). `upper` and `lower` are the Standard's default case conversions (3.13, toUppercase and
toLowercase): the sharp s becomes two capitals, a ligature its letters, the dotted capital I an i with a dot
above; the one condition of the mappings that is no matter of a language, Final_Sigma, is applied (a cased
letter before the sigma, with only characters between that case ignores, and none after it in the same way; a
character that is both cased and ignored is passed over, as the Unicode Consortium's own library passes over
it). Nothing depends on a language: the mappings for Lithuanian and the Turkic languages are not made.

The tables are a module of their own, `CHARTABLES` (`rt/lib/chartables.a68`), generated by
`rt/lib/gen_chartables.py` from the files of the database (`make chartables`; `contrib/download_prerequisites`
fetches the files into the prerequisite cache): the classes as rows of ranges, the simple mappings as pairs of
rows, the full mappings where they differ. They are Unicode's data and are used under the Unicode License V3,
whose notice lies beside them (`rt/lib/UNICODE-LICENSE.txt`). The rows are written as lines of text that the
module unpacks when it is elaborated: as displays of fifteen thousand numbers they cost every program that
accesses `CHARS` 0.6 s of its compilation (3.9 s through C), as text 0.3 s. For the code points below 8192
(Latin, Greek, Cyrillic and the other scripts up to Greek Extended) `CHARS` makes rows with an element each
when it is elaborated, so that a character of them costs one look; beyond, the ranges are halved.

A text of 32 million characters, held as a value; seconds, the program that only makes the text taken off
(the least of three runs each, 2026-11-12):

| Routine | 1 worker | 4 | 16 | 64 |
|---|---|---|---|---|
| `upper`, Latin letters | 0.25 | 0.06 | 0.02 | 0.01 |
| `upper`, Greek letters | 0.25 | 0.07 | 0.03 | 0.02 |
| `lower`, Greek letters with 5.3 million capital sigmas | 0.68 | 0.18 | 0.06 | 0.04 |
| `upper`, Latin letters with 32 thousand sharp s (the text grows: made in one pass) | 0.59 | 0.35 | 0.30 | 0.29 |
| a plain loop with `to_upper` | 0.26 | | | |
| a plain loop that counts with `is_alpha` | 0.15 | | | |

With the ranges halved for every character beyond Latin-1, as it was first built, the Greek text took 2.4 s
with one worker.

Tests. `tests/lib/chars.a68` runs on every engine: the seven-bit characters against the rules of the C library's
plain setting written in the test, characters of other scripts and the full mappings written out, long texts
against a loop over their characters. `tests/tools/chars-check.py` (in `make check-lib`) takes every code point,
on a compiled engine: `tests/tools/chardump.a68` writes what the modules say (the classes as ranges, every
mapping, three sets that show the final sigma from outside, the white space of `words`), and the tool compares
it (1) with what it derives itself from the files of the database of the tables' version, reading them with its
own code and deriving Alphabetic, Lowercase and Uppercase from the general categories and the primary
properties instead of the derived file the generator reads; and (2) with Python, for which the tables are
generated anew for the version of Python's `unicodedata` (16.0.0 here): the general categories, Lowercase and
Uppercase, the full mappings of every character and the final sigma. Both need the files in the cache and say
so when they are not there. Fifteen defects put into copies of the modules, the tables and the generator, one at
a time, all fail the tool.

## `ENCODINGS` (`rt/lib/encodings.a68`): texts as bytes and bytes as texts

UTF-8 writes every code point of a text as one to four bytes. A text is a row of characters, each a Unicode
scalar value; a byte is a `BITS8`.

| Export | C library | Yields |
|---|---|---|
| `utf8_of (s)` | `wcstombs`, `c32rtomb` | the bytes of the text, from one on |
| `utf8_length (s)` | | their number |
| `text_of_utf8 (b)` | `mbstowcs`, `mbrtowc` | the text the bytes stand for, a `STRING`; U+FFFD, the replacement character, for every maximal part of an ill-formed sequence |
| `utf8_characters (b)` | | the length of that text |
| `ill_formed_at (b)` | | the least index at which an ill-formed sequence begins, `LWB b - 1` when the bytes are well formed |
| `is_utf8 (b)` | | whether the bytes are well formed (no bytes are) |

All are `PURE`. Well formed is what table 3-7 of the Unicode Standard has: no longer form than a code point
needs, no surrogate, nothing above U+10FFFF, no byte missing. Bytes that are not well formed have a text all
the same, by the practice the Standard recommends and browsers follow: a byte that begins nothing is one
replacement character, and so is the beginning of a sequence that breaks off, as far as it goes (`E0 A0 41` is
U+FFFD and `A`; `ED A0 80`, a surrogate, is three of them). So `text_of_utf8` never fails, and who must know
asks `is_utf8`.

How they work. Where a unit begins (a sequence, or such a part of an ill-formed one) is decided by the three
bytes before a byte and the three behind it at most: a byte that is no continuation byte always begins one, and
a continuation byte does unless the unit of the nearest such byte before it reaches it. So a piece of a long row
finds its first unit by itself, and the numbers (`utf8_length`, `utf8_characters`, `ill_formed_at`) come from the
kernels, with as many workers as there are. `text_of_utf8` makes its text leaf by leaf, each leaf the units that
begin in it, by tasks, and puts the leaves one behind the other: that copies the text once more, which costs
little beside what reading a character costs. `utf8_of` counts first and then puts the bytes into the result in
one pass by the worker that calls, as the texts made of texts are made (above): a byte costs little. Both were
measured the other way too (below). A leaf is as many bytes as it is characters elsewhere: a piece of bytes
stands for at most so many characters.

A text of 32 million characters of one to four bytes each (80 million bytes), held as a value; seconds for a
call, from ten calls of a routine that yields a number and five of one that yields a row, the program that only
makes the text or the bytes taken off (the least of three runs each, 2026-11-12):

| Routine | 1 worker | 4 | 16 | 64 |
|---|---|---|---|---|
| `utf8_length` | 0.08 | 0.02 | under 0.01 | under 0.01 |
| `utf8_of` | 0.36 | 0.28 | 0.34 | 0.36 |
| `utf8_characters` | 0.43 | 0.13 | 0.04 | 0.01 |
| `is_utf8` | 0.45 | 0.13 | 0.04 | 0.02 |
| `text_of_utf8` | 0.75 | 0.38 | 0.24 | 0.22 |
| a plain loop that counts the bytes of the text | 0.06 | | | |
| a plain loop that counts the bytes that begin a character | 0.23 | | | |

`utf8_of` is held by the one pass that puts the bytes into its result, `text_of_utf8` by putting its leaves
together and by the memory of its result, which it gets twice. The two were measured the other way as well, a
single call each (which also gets its memory from the system for the first time): `utf8_of` in one pass 0.42 s
with one worker and 0.33 s with sixteen, in leaves by tasks 0.56 s and 0.25 s, a third more and a quarter less;
`text_of_utf8` in leaves 1.13 s and 0.35 s, in one pass after a count 1.51 s and 0.93 s. The engine's code for a
unit is plain (a routine called for every sequence of more than one byte, every value in the frame): a byte
read costs about five nanoseconds with one worker.

`tests/lib/encodings.a68` checks every routine against plain loops written in the test; the loop that reads
bytes goes by the Standard's table of forms, a row for each, where the module has a chain of conditions. Every
row of up to three bytes over fifteen bytes at the edges of the table's ranges and every row of four over seven
of them; bounds that do not begin at one; a row long enough for tasks whose sequences lie across the places
where leaves meet, with one byte changed there; and rows of four-byte sequences behind none to three single
bytes, so that on any machine a leaf begins with the second, the third and the fourth byte of a sequence.
`tests/tools/utf8-check.py` (in `make check-lib`) compares the module with another implementation, Python's
decoder and encoder: every row of one to four bytes over 23 bytes (292 560 rows), two thousand rows drawn by a
rule both sides have, four rows of 200 000 bytes whole and with bytes changed, and the bytes of every character
there is. Thirty-three defects put into copies of the two modules, one at a time (a longer form, a surrogate or a code
point above U+10FFFF taken, a wrong part of a sequence that breaks off, a piece that looks two bytes back or
begins a unit at its first byte, leaves put together in the wrong order, a text for C without its last byte,
and others): thirty-two fail a test, twenty-six of them both `tests/lib/encodings.a68` and the comparison with
Python; the one that does not (the zero behind a text for C never assigned) cannot show, since storage fresh
from the heap is zero on every engine.

## `CTEXTS` (`rt/lib/ctexts.a68`): texts as C has them

A C function takes a text as a pointer to its bytes, which end with a zero, and hands one back as such a
pointer into memory of its own (`spec/foreign_interface.md`). The bytes are UTF-8 here.

| Export | Yields |
|---|---|
| `c_string (s)` | a name of a row on the heap with the UTF-8 bytes of the text and a zero behind them |
| `text_at (p)` | the text at a handle (`FOREIGN`): the bytes up to the first zero, read by `text_of_utf8`; the empty text for the null handle |
| `bytes_at (p, n)` | `n` bytes of the C side's memory from the handle on; none for the null handle |
| `text_in (bytes)` | the text in a row a C function was lent to fill: up to the first zero, all of the row when it has none |

```algol68
ACCESS CTEXTS
BEGIN
  PROC (REF BITS8) FOREIGN c_getenv = NEST C "getenv";      { char *getenv (const char *) }
  PROC (REF BITS8, INT) FOREIGN c_getcwd = NEST C "getcwd"; { char *getcwd (char *, size_t) }
  print ((text_at (c_getenv (c_string ("HOME")[1])), newline));
  [1 : 4096] BITS8 buffer; c_getcwd (buffer[1], 4096);
  print ((text_in (buffer), newline))
END
```

The pointer a `char *` parameter takes is the name of the first byte: `c_string (s)[1]` where the hole's
parameter is `REF BITS8` (written as a subscripted row, which is also what makes the reference engine lend the
whole row; `spec/foreign_interface.md` section 12). A null character in the text ends it for the function. The
conversions are those of `ENCODINGS`, our own text; the two functions of the C library that read the C side's
memory (`strlen`, `memcpy`) are called under their own names. `text_at` and `bytes_at` call C and are no pure
routines; `text_in` is one.

`tests/lib/ctexts.a68` carries a text with characters of every length through the environment of the process
(`setenv`, `getenv`) and back, reads a text of the C library itself (`strerror`) and a row that `getcwd` filled,
and compares lengths with `strlen`; what it prints depends on no machine.

## `RANDOM` (`rt/lib/random.a68`): a seeded, value-returning generator

`Seed` is a `BITS` state, `Draw` a `STRUCT (Seed next, REAL value)`. `seed_of (INT)` makes a seed,
`next_seed` steps xorshift64* (BITS operations only: no integral overflow), `value_of` gives the state's
top 53 bits as a `REAL` in [0, 1), `draw` steps and yields both, `random_row (seed, n)` n values,
`nth_seed (seed, k)` the k-th successor. The Report's `random` and `last random` keep shared state and
are ineligible in deterministic bodies (`doc/purity.md`); this generator is usable there because its
state is a value. (The Report's generator is in the standard prelude: `next random (a)` steps the integer
that `a` names, `a := (a * 6364136223846793005 + 1442695040888963407) MOD (max int + 1)`, and yields its top
53 bits as a real in [0, 1); `random` is `next random (last random)`, RR 10.5.1.b, and `last random` starts
at `ROUND (max int / 2)`, RR 10.5.1.a. Assigning to `last random` repeats a sequence, on every engine.)

## Tests

`make check-lib` runs `tests/lib/*.a68` under the three engines against shared goldens; the tests name no library
file, the modules are found by their names. It also verifies that `rt/lib/chartables.a68` is the generated text and
runs the comparison of `CHARS` with the Unicode Character Database (above), when the cache has the files, and that of `ENCODINGS` with Python's UTF-8. `make check-workers` runs them on the compiled engines with 1, 4 and
128 workers and reads the pool's report for `KERNELS` and `TEXTS`: the long ranges were searched, cut and made by tasks. `make check-generated` compares
`rt/lib/modules.index` with what the generator writes from the build's identification, and `tests/run/fail_library_hint*.a68`,
`tests/mod/fail_hint_*.a68` and the transcript `tests/repl/library_hint.in` show the hints (a library of its own, an
index written by hand, a module of the library hidden by one of the same name). `tests/mod` holds the tests of the search itself (modules beside a
program, in a directory of `-I` and of `PA68_LIB`, a Markdown module, a missing module, a cycle).
`tests/run/platform.a68` checks what the platform record must say on every machine and reads it in a pure routine
and a parallel loop; `tests/run/platform_values.a68` prints its values, on which the differentials compare the
engines. `tests/tools/platform-check.py` (in `make check-start`) has the runtime's reader read generated systems
(`tests/native/platform_test.c`) and compares with a model of the text the reader replaced, and what every
engine prints of the record with the model's reading of this machine.
