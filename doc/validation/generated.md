# Generated programs

Hand-written tests have the shapes their author thought of. The generators write programs that nobody wrote. The targets
are in [Validation](../validation.md), and every one takes `SEED=n COUNT=n`.

| Kind | Tool | In the check | More |
|---|---|---|---|
| the language | `a68gen.py`, `fuzz-check.py` | `check-fuzz` | `fuzz` |
| loops whose bodies run on devices | `vecgen.py`, `vecfuzz-check.py` | `check-vecfuzz` | `fuzz PROFILE=vec`; on demand `fuzz-vec-device` |
| calls of C | `ffi-gen.py` | `check-ffi` | `fuzz-ffi` |
| nested ranges whose variables `gdb` is asked for | `debug-check.py` | `check-debug` | `fuzz-debug` |
| modules | `mod-gen.py`, `modpub.py` | `check-modgen` | `fuzz-mod` |
| lifetimes of what modules declare | `mod-life.py` | `check-modlife` | `fuzz-modlife` |
| routines that modules publicize, compiled whole and apart | `publics-gen.py` | `check-sep` | `fuzz-publics` |
| parallel clauses | `par-gen.py` | `check-par` | `fuzz-par` |
| units where a `PURE PROC` is required, balanced operands | `qualify-gen.py` | `check-qualify` | `fuzz-qualify` |
| trims and bounds of rows | `trims-gen.py` | `check-limits` | `fuzz-trims` |

The tools lie in `tests/tools`.

## Rules for a generator

- A new construct of the language goes into the generator as well as into the tests.
- The programs of a seed keep their text when a shape is added: the new shape is drawn behind everything else.
- Count how often a shape occurs before you believe that it finds nothing.
- Prove a new shape: put a defect back that it is meant to find.

## Programs of the language

### What `a68gen.py` writes

A walk through the grammar with a table of symbols, so every program is well formed. It uses

- declarations of every plain mode, rows, flexible rows, structures, unions;
- routines with names and routines as parameters, recursion, routine variables;
- all choice clauses, loops, nested ranges;
- priorities, operators and modes that an inner range declares again;
- in the profile `pa68`, every clause that may stand after `ASYNC`: closed clauses, choices with an enquiry that
  declares, displays, `DPAR` and `DPAR FOR`.

### Why its programs end

Loops run a few times, divisions and indices are guarded, and integers and reals are held in a small range. So no engine
and no oracle fails.

### What it prints

Everything goes through one routine, `show`, in forms that every oracle writes alike: `whole (i, 0)`, `fixed (x, 0, 6)`,
characters and truth values.

### Choosing programs

`make fuzz SEED=n COUNT=n PROFILE=NAME SIZE=n`. The profile is `report` unless named, and `SIZE` says how long a program
gets.

### Profiles
| Profile | Runs on | What is different |
|---|---|---|
| `report` | PA/68, Genie | the Report's language alone |
| `ga68` | PA/68, GNU Algol 68 | output through `puts`, no reals, no routine that yields a routine text |
| `pa68` | PA/68 | longer integers, bits, functions, deterministic bodies, storage read before it is written, declarations elaborated again |
| `vec` | PA/68, on devices and without | loops of their own kind: [Loops on devices](#loops-on-devices) |

### Comparing

`fuzz-check.py` compares the output, and whether the status was zero. `--engine NAME=COMMAND` names an engine, also with
settings of the environment before it.

A program that every engine refuses or fails is a defect of the generator, and is reported as invalid.

### Reducing

With `--reduce`, a program that shows a disagreement is made shorter line by line while the disagreement stays. It lies
in `fuzz/` of the build directory, with every engine's output.

`--only K` writes one program again.

## Loops on devices

### What is generated

`make fuzz PROFILE=vec` writes programs whose `DPAR FOR` bodies a device may run (`vecgen.py`). A program ends, or
fails in its last loop.

- Rows of every plain mode, in `VEC` storage, on the heap and on the stack: whole, trimmed, a column, a field, of a
  module, or yielded by a loop.
- Loops from any bound, by any step, up to both ends of the integers, and of no turn.
- Bodies with variables, choices, inner loops, jumps, and every operation of a device, in every size. Some variables are
  read before they are given a value.
- Loops in routines, futures, parallel clauses, the units of a `DPAR`, and other loops.
- Operations of the library on whole rows beside them.

### What a launch is given

Some bodies read dozens of rows, so that the record of a launch is long.

A loop that runs again meets another value, on which its result hangs. A routine that is called again is given other
rows and another value. So a launch that keeps something of the one before yields a wrong result.

### Routines

Some bodies call routines: small ones of the program, a parameter of the routine around the loop, or one that is declared
anew in every turn of a loop.

A parameter is given another routine at every call. Among them are two with the same text and other surroundings.

In some programs the last loop calls routines of a module compiled apart, under the checks that the program does not have.
Operations of both stand in one body, and many leave the numbers. The interpreter says whether it fails.

### Loops beside each other

The constituents of a parallel clause and the units of a `DPAR` are different loops over different rows. So are a future
and what the program does before it awaits it.

Where the real check is off, one of the two may make a value that is no number, and the other none. The marks of one
launch must not become the other's.

### Loops that no device runs

Among the loops stand some with one thing that no device does, each with the reason that the compiler must give.

Behind the head of every loop a comment says what is expected of it: the verdict, how often it runs, and in which
storage the rows lie that its body reads.

`devtext-check.py` holds the rule to a second form in Python over the programs of the tests.

#### Reasons that no program meets

The compiler names the first such thing of a body. Some are never the first, also in a body written to have them.

What makes the row, the structure or the name comes before

- a bound of a row that is not captured, or a slice of one;
- a field of a structure;
- a dereferencing that copies;
- a local name used otherwise, or an assignation to a name that is no variable.

A program is refused, or a routine or a generator comes before

- a jump out of the body, a store into a frame further out, a scope.

No text is known that makes an element put elsewhere than into the result, or an instruction no device runs.

### Iterations that fail

In the last loop of some programs one iteration fails, or two, or every one from some iteration on, by any check, at the
beginning, in the middle or at the end. The one with the least index counts.

Subscripts lie outside their row, dimensions outside those of the row, and places outside the width of bits.

The first line of a program says where it fails, and the judge holds it to that. A failure before the loops would hide
them all.

### Values that show one wrong bit

A program prints a checksum over the bits of all elements of every result. The rows have the ends and the edges of each
mode among their elements.

Where the real check is off, infinities and values that are no numbers go through the bodies. Their bits are compared
too.

A row that holds a value that is no number is printed twice, once with one pattern for all of them. The line with their
bits begins with `~`, so that a difference in these alone can be told.

### Where a program runs

The reference interpreter is the authority. Against it `vecfuzz-check.py` holds

- the native program without a device, with and without `--opt`;
- simulated devices, with memory shared and with copies, computing on the host's entry or from the OpenCL C text; one
  without `binary64`;
- [the stand-ins for the drivers](../vec/backends.md#drivers-for-the-tests);
- two devices, alike and unlike, and two of CUDA's stand-in;
- [every loop divided](../vec/bodies.md#a-loop-divided) among three unlike devices, or among two of the stand-in;
- few and many workers, the model's own choice, the collector's stress mode, and C;
- one of these with the word [`verify`](../vec/verify.md): every loop that a device did is compared, and nothing differs.

#### Which program goes where

The seed deals these out, so that a few programs meet them all. `--all-configs` gives every program all of them, as the
nightly matrix does.

### What a run may say

Every line that a run writes to its standard error is judged. The judge has a list of the forms that the layer's report
may have, with nought where something was refused or failed.

Every other line must be one that the interpreter writes too. A compiler that says anything beside an executable is a
disagreement.

### Where a body went

That the values agree does not show that a device computed them. The judge reads the layer's report too.

#### Held to the program

- Each body has the verdict that its loop's comment names, needs every format it computes in, and has the program's
  checks.
- Every loop that must ask for a device does.
- Every such loop whose rows are not on the stack reaches a device that takes a text. The simulated device that enters
  the host's code is reached by those whose rows are `VEC` storage.
- Without a failing iteration, only a loop that may make a value that is no number has marks. On the simulated
  device that enters the host's code, every loop does whose result holds one.

#### Held to the configuration

- Every configuration has a list of what may become of a body there. Under `offload=always` a body stays on the host for
  a row that the device does not reach, or for more captures than a launch takes.
- Configurations that offer every body to a device that takes a text, and run the same executable, count the same outcomes
  in a run, whether the device's memory is shared or its own.
- A driver counts a launch for every body that reached it.
- Where every operation is offered, those of the library are all done on the device.

#### What the rules find

The report counts bodies and does not name them.

That configurations agree needs no knowledge of the program. It finds a text that marks too often, and a body
that one backend refuses. The others find what goes wrong on every device alike.

### What a batch must have

Shapes and operations are counted, and so are the outcomes. A batch that lacks one which a batch of its size has with
certainty fails, as a disagreement does.

The counts are those of programs of size 12 and more. A batch of smaller ones says that its classes are not judged.

### The batch of the check

The first iteration is computed by the host, which measures it. The batch of the check has a failure of every check behind
it. Nothing else gives a body back in those programs.

One of them names a dimension far outside those of its row, and another a subscript far outside its bounds.

Every program of that batch also runs on the simulated device that enters the host's code while the collector is at
work. The device's thread runs no collection.

### Making a disagreement smaller

`--reduce` takes units, lines and parts of formulas away while the same configuration differs in the same way. If a body
had reached the device, one still must. It says when none had.

### The stand-ins are held

No generated program computes on a device of the machine by itself. The files of the stand-ins are looked at and loaded
before a batch, and every configuration is asked once which device it has.

A run that has another device, or none, stops the batch. If a stand-in's file is lost while the batch runs, programs
already at work may load the machine's own library. It shows them no device.

### The devices of the machine

No variable of `make` names a device, and `check-vecfuzz` reads what `make` would run for a check and for the nightly
matrix, whatever the environment holds.

`make fuzz-vec-device` is the exception, made on demand only. It runs a batch on the stand-ins first. If nothing in it
disagreed, its programs run on the machine's own devices, one at a time.

Only programs that end go there. The kernel's own tests are all that keeps a failing program inside its buffers on a
device: with a defect in one, the kernel would reach memory that is not its own.

#### What ends it

The first disagreement ends the run, and so does a new line of the graphics driver in the kernel's log. The program is
kept as it is: a shortened text has been seen by no stand-in.

## Calls of C functions

### What is generated

For every seed, `ffi-gen.py` writes three texts:

- a C library of functions with random signatures;
- a PA/68 program that calls them;
- a C program that makes the same calls.

The C program's output is what every engine must print.

### The shapes

- every scalar mode as a parameter and as a result, with enough parameters that each class runs out of registers;
- names of scalars, also the nil name, one name twice, and an element of a row that the same call lends;
- rows by value and behind names, whole and trimmed, also without elements;
- structures of every class of the calling convention, by value, behind names, and in rows;
- objects of the C library, read, assigned to and lent;
- calls by the identifier and through a routine variable, also deep in a recursion.

### What the functions do

Each folds all it is given into a checksum, writes what it may write, and yields a value that shows its type's sign and
width.

### Beside the calls

- Every program has futures that allocate, so threads run and collect beside the functions.
- Some functions are marked `BLOCKING`.
- In half the programs, a constituent of a parallel clause makes the calls. Then a marked function runs on a helper
  thread.

### When engines disagree

The three texts and the library are kept in `fuzz/ffi/` of the build directory.

## Generated programs with modules

### Why there is a model

The front end decides what the module facility does, for all engines alike. So they agree even where it is wrong.

The tools therefore have a small second implementation of Companion M, and every engine is compared with what that model
prints.

### The first kind: ranges

`mod-gen.py` declares modules in programs, routines, loops, preludes, enquiry clauses and packets.

- Heads call modules of the same range, of ranges around, and of packets, with and without `PUB`.
- Clauses access them anywhere, also textually before the declaration and in the constituents of parallel clauses.
- Texts jump out of access clauses, to labels, to `fin` and to `stop`.
- A module of a range may hide one of a packet.

### The second kind: what a module publicizes

`modpub.py` (`--kind publicized`) declares modules inside modules, most of them publicized, often under the indication
of another one. They publicize identifiers, modes, and operators with priorities, so that a value shows which
declaration was taken.

### Texts that must be refused

Of every program the tools write versions with one fault, and the reference interpreter must refuse each with its code:

- cycles of heads, and clashes in a revelation;
- a missing `PUB`, and a `PUB` where nothing is publicized;
- declarations and labels where none may stand.

### Programs without an engine

`--model-only` makes the programs of a seed and runs their model alone. A candidate that the model cannot finish is left
out, and the next one is drawn.

So is a candidate that prints too little or hardly invokes a module. The candidates go on until one is worth a run, so
every seed has its programs. The last line names those that took many.

### What they do not make

- jumps into the prelude of a module that is done;
- bounds of modes that a module on the stack hands on;
- semaphores among constituents that access modules;
- a module and a mode of one word in one revelation;
- a packet that begins with a pragmat;
- accesses of `JIT` and `GA68`;
- sessions, `E-MOD-14`, and costs.

The tests of `tests/mod` have those. `tests/mod/access_parallel_reveals.a68` and `access_parallel_modules.a68` hold
another rare shape: an operator that a revelation brings into a parallel clause.

## Lifetimes of what modules declare

### What is tried

What a module declares lives as long as the invocation that made it (Companion M, 3.4 (5)). `mod-life.py` takes each
kind of thing out of an access clause in every way it knows.

It has two sets:

| Set | The module |
|---|---|
| `ranges` | is declared in a range |
| `stack` | is a packet, on the stack |

### The verdict

- A program `leak_*` ends with status 1 and `F-scope` on every engine, and never writes the value.
- A program `plain_*` ends with status 0 and the output of the reference interpreter.
- A clause that invokes the module before its definition is elaborated ends with `F-undefined-value`.

### How many

The check takes a selection by the seed. `COUNT=0` runs them all, as the nightly matrix does.

## What modules publicize

### What is tried

A program compiled against the interfaces of its modules means what it means compiled whole. `publics-gen.py` writes
chains of up to three module packets that publicize routines, and a program that applies them.

### How a public value comes by its routine

- by the routine's text, or by another name of a routine;
- by a clause that declares routines of its own, or by a choice;
- by the call of a routine that picks one;
- as a part of a variable, a row, a structure or a union, or behind a name;
- as an operator, as a routine that yields routines, in a format's replicator, as a future.

### What stands among them

- integers and names;
- variables of modes made at random, in which a row stands in every position of a declarer: actual, virtual and formal;
- modes, with an operator `=` of their own;
- private declarations of every kind;
- commas behind which a list goes on, and commas followed by a new declaration, of the same kind or another.

So the places of a module's object, what its interface carries as text and what it leaves to a hole come in many orders.

### How the program applies them

In place, through a routine that yields them, through a variable, in a loop, in a routine text, and in the bodies of a
parallel loop. The modules stand in one access clause or in several.

Some programs have two modules that do not know each other, and a third over both. They are invoked in either order,
and each may keep the third one's routines, where the rule allows it.

### Programs that must fail

Many programs end with an assignation that keeps a routine too long, and must fail with `F-scope` there and nowhere
before.

In others a routine of one module fails, called by a later module in its prelude or in a routine. The failure must name
the module and the line of the text that failed.

### The model

It works out the output from the tree it wrote, scopes included. No engine is asked for the expectation, and a
diagnostic where none is due is a failure too.

### How a program is compiled

- From its sources, on the reference interpreter and natively.
- From its modules' objects and interfaces: natively, through C, on the reference interpreter, and in the interactive
  engine.
- With the optimiser for all the texts, for none, and for some of them only.

### What they do not make

- modules on the stack, and access clauses inside a module;
- names other than those of integers;
- sessions.

The tests of `tests/sep` and `tests/mod` have those.

The last line of a run counts the shapes. A run fails where one is rarer than chance allows for the number of programs.

## Parallel clauses

### Why they can be compared

The Report leaves the order of the constituents open. PA/68's engines have one discipline, written twice: in the
reference interpreter and in `rt/c/pa68par.c`. So one checks the other.

### The programs

Constituents print, raise and lower semaphores, count, loop, jump out, stop the program, and start clauses of their own.

There is no loop without an end and no jump back, so a program ends or comes to `F-deadlock`.

### What must agree

The output, the failure with every halted constituent by its path and position, and the status.

## What a position qualifies

### Why it has a model

The front end decides what a routine text and the name of a standard routine are where a `PURE PROC` is required, for all
engines alike.

So `qualify-gen.py` works the verdict out by itself. It enumerates the derivations that Foundation 6.2, 6.3 and 2.13.4.1
admit.

For an operator it goes through the three steps of 2.13.4.1 as well. The two ways must come to one verdict.

### What stands in the position

- routine texts, with an effect and without;
- standard routines, eligible and not, and a routine of the program's own that has such a name;
- routine values, pure and not, and `SKIP`;
- these under parentheses, blocks, casts, choices, `EXIT` and access clauses, three deep.

### The positions

- sources, parameters, units of displays, results, elements of rows, unions;
- the bodies of `DPAR`, `DPAR FOR`, `ASYNC` and of a pure routine text;
- operands of operators with one and two operands, declared in one to three ranges for `PROC`, `PURE PROC`, rows and unions;
- the primary of a call and of a slice, and the source of a `PURE OP`.

### What is compared

A case that the model refuses must get the model's code. One that it takes is run, and prints which routine its value is, or
which operator was identified.

The last line counts the operands in which a qualification decides, and those in which it would fit and must not.

### What it does not make

Texts that hold values of the ranges around them, modules and sessions. The tests have those.

## Trims and bounds of rows

`trims-gen.py` writes trims and revised bounds of rows of one to three dimensions, with and without elements, around the
row's bounds and at the ends of the integers. A model in exact integers says what each must yield.

[Rows at the ends of the integers](properties.md#rows-at-the-ends-of-the-integers) says how the check uses it.
