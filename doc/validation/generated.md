# Generated programs

Hand-written tests have the shapes their author thought of. The generators write programs that nobody wrote. The targets
are in [Validation](../validation.md), and every one takes `SEED=n COUNT=n`.

| Kind | Tool | In the check | More |
|---|---|---|---|
| the language | `a68gen.py`, `fuzz-check.py` | `check-fuzz` | `fuzz` |
| calls of C | `ffi-gen.py` | `check-ffi` | `fuzz-ffi` |
| modules | `mod-gen.py`, `modpub.py` | `check-modgen` | `fuzz-mod` |
| lifetimes of what modules declare | `mod-life.py` | `check-modlife` | `fuzz-modlife` |
| routines that modules publicize, compiled whole and apart | `publics-gen.py` | `check-sep` | `fuzz-publics` |
| parallel clauses | `par-gen.py` | `check-par` | `fuzz-par` |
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
- priorities, operators and modes that an inner range declares again.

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

### Comparing

`fuzz-check.py` compares the output, and whether the status was zero. `--engine NAME=COMMAND` names an engine, also with
settings of the environment before it.

A program that every engine refuses or fails is a defect of the generator, and is reported as invalid.

### Reducing

With `--reduce`, a program that shows a disagreement is made shorter line by line while the disagreement stays. It lies
in `fuzz/` of the build directory, with every engine's output.

`--only K` writes one program again.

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

## Trims and bounds of rows

`trims-gen.py` writes trims and revised bounds of rows of one to three dimensions, with and without elements, around the
row's bounds and at the ends of the integers. A model in exact integers says what each must yield.

[Rows at the ends of the integers](properties.md#rows-at-the-ends-of-the-integers) says how the check uses it.
