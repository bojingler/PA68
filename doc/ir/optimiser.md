# The optimiser

For whoever changes `src/ir/opt.a68` (module `OPT`). `--opt` runs it on `pa68c`, `pa68run` and `pa68ir`, before any
engine sees the IR. It adds no operation, so every engine takes the result.

## What it does

### The passes

- It puts short known routines in the place of their calls.
- It splits branches on conjunctions without effects.
- It gives local variables whose names stay private a frame slot in place of their generators.
- It forwards and promotes frame slots to the values stored in them.
- It deletes values nobody uses, and stores no load reaches.
- It removes environ brackets that nothing observes.
- It renumbers what is left.

`verify` runs over the result.

### What it rests on

An instruction defines its value once. The rewrites keep that, and the rule that an operand is an earlier instruction.

### Age and copy entries

A clause of labels that a text reaches keeps its entries, and what stands inside them observes the bracket around.

### What observes a bracket

A local generator, a `closure`, an `env`, a check of a yield, and an instruction that makes tasks. Where one stands
between an `enter` and its `leave`, the bracket stays.

### One routine at a time

The passes work on a copy of a routine's code with its own numbers and lists (`routine_code`). The routines are done in
a `DPAR FOR`, and the unit is put together in their order.

`routine_code` is pure, so it calls no routine it is given. It takes operands by `operand_places` and
`operand_values_by`, and does the work in a loop of its own.

## Local generators

### Which become a slot

The generator of a plain variable, or of a flexible row that starts without elements, whose name is only assigned to,
dereferenced or voided. A name that is sliced, captured, passed on or yielded keeps its generator (`replace_locals`).

The slot holds the variable's value: an assignation is a store, and a dereferencing is a load.

### What the slot starts with

A generator makes its variable afresh at every elaboration. A slot is cleared where the routine is entered, and there
only. So the zero pattern of the mode is stored where the generator stood (`skip`, then `st`).

Without it a variable would keep, in the next turn of a loop, what the turn before gave it.

### When the store is left out

When every way from the generator assigns to the variable before it reads it. `read_before_given` walks the branches of
the routine to find out, and a way that comes to a reader first settles it.

The walk looks at a bounded number of instructions (`most_looked`) and is given up behind them. The pattern is stored
then, which is right for every variable; it is only not needed for every one.

### Why this holds in a copy

The walk asks about the ways inside the routine's own text. They are the same wherever that text is put afterwards: in a
loop, in the body of a `DPAR FOR`, in a copy.

### Bounds of the declarer's own

A flexible row whose declarer writes bounds other than `1 : 0` keeps its generator (`starts_empty`). It starts with those
bounds, which no pattern has.

The generator is also elaborated where nothing reads what it made. Its bounds may have effects, and a row that cannot be
had is a failure, with the optimiser as without it.

## Putting a routine in place

### Which routines

One that is known at the call and is no longer than the budget. How deep calls in such a text are followed is bounded
too.

The bounds are part of the processor's record, and `--tune=` sets them: `inline-budget`, `inline-depth` and
`inline-growth` (`doc/options.md`).

### At which calls

- A short one, of at most a third of `inline-budget`, stands in place everywhere.
- A longer one stands in place in a loop, or while its texts stay within the growth bound.

The body of a `DPAR FOR` counts as a loop. The units of a `DPAR` do not.

### What changes in the text

It gets slots, labels and lists of its own. Accesses to outer frames are counted from the new place. A bracket is added
where the routine makes names.

A routine that makes none and judges a yield by its current environ gets a fresh age instead (`env` 1), once at every
place. It costs less than a bracket.

### Routines that only fail

One that fails on its only path is never put in place, like the prelude's message for a write that the system refused.

Its values would join the frame of the routine around it, and would be cleared at every call.

`tests/tools/cold-check.py` reads this from the native text.

### Where `LONG REAL` is refused

[The browser's engine](../web.md) refuses `LONG REAL`. There no routine with an instruction of such a mode is put in place
(`keep_long`).

In place, its instructions would keep the nodes of the standard environment, and those are exempt from the refusal.

## Routines known inside a body

### The problem

A body takes what it applies from outside as parameters. So a call in it is the call of a routine value.

### The body of a `DPAR FOR` and the units of a `DPAR`

Such a body is made in one place. Where the argument there is known, so is the body's parameter, and a call of it is put
in place like any other. Bodies in bodies are followed.

Known is a `closure`, or a slot that is stored once with one, as `PURE PROC f = ...` is. The declaration is complete
when the body starts (`E-CAP-5`).

The body of a future is left alone.

## Copies of a routine

### Why

`map_real` of the library hands its routine parameter on to a body. There the parameter is whatever the callers give, so
nothing can be put in place.

A call that gives a known routine therefore calls a *copy*, made for that routine. In the copy the parameter is that
routine.

### For which parameters

- one that the routine hands to a body it makes;
- one that it calls itself, for a simple routine;
- one that it gives on to a known routine at such a parameter, for a simple routine.

*Simple* is a routine without a range and without a name of its own. A routine that is given must be short enough to be
put in place.

A reduction of the library with a simple routine is a chain of such copies.

### Which routines are copied

Those that name frames through slots only, and no routine but the bodies they make.

Not copied is one that has a routine text, a frozen text, a future or a parallel clause of its own, or a jump out of it.

### Where a copy stands

It is the child of the routine with the deepest frame among those that the routine and the given routines were made
over. So all of them lie on its static chain.

What the routine reached through its static link lies further up by that many frames.

### How a copy looks in a dump

It has a number behind the routines of the lowering, and no name: `routine N routine copied from LINE:COLUMN`.

Copies that modules make among themselves are not in a program's dump.

### When the original goes

Where every call of a local routine has a copy, its own `closure` goes, and the load of its age. The copies are called
with the primal scope, and observe no environ.

## What stands in place in a copy

### In a loop

The given routine stands in place, as any routine within the budget does.

### Outside a loop

It stands in place only where it is *light*: simple, without a slot, with one yield at its end, and with plain values
alone.

### Why the difference

What needs clearing in a frame is cleared at every call of the routine that holds it, whether the text is reached or
not.

The words of a light routine are written before they are read, so they need no clearing.

The tree of the library's reductions has many places where its routine is called, and a short row reaches none of them.
A routine that needs clearing would make every short reduction pay.

### Parameters

In a copy, the parameters of a simple routine are the argument's values and not slots. A routine with a local generator
keeps its slots.

### Routines that stand in place keep what they were given

So `PURE PROC doubled = ([] REAL r) [] REAL: map_real (r, f)`, put in place, calls the copy of `map_real` for `f`.

### Continuations and C routines

- Where the routine of a module on the stack is put in place, its continuation is known and stands in place too.
- A C routine that is given to a short routine is called where the short one stood.

## The bounds of the copies

### Why there are bounds

One copy for a routine and what it is given is no bound. A routine with many routine parameters that calls itself with
the list shifted asks for a copy for every order of them.

### The rule

- The copies of one routine may add no more instructions than the growth bound.
- A routine that is itself within the bound may have a few copies whatever they add (`few_copies`).

A copy weighs the instructions of its routine and of all bodies made in it.

### Which calls get one

Routines are rebuilt in their order, and copies in the order they were asked for. So the text alone decides, and the
result is the same at every compilation.

A call that gets none stays as it was, and the account says so.

### The sites of a routine in place

The sites known without looking into bodies are judged by their own number. Those known through a body are judged by the
number of all. So the second rule takes nothing from the first.

## One thing a program can tell

A routine that is handed on before its declaration is elaborated is undefined by the Report. As a value it is
`F-undefined-value`. Where a copy is made it runs, as an early call of a declared routine does.

## The optimiser's account

`pa68c --explain-opt` runs the optimiser as `--opt` does and writes to the standard error what it did, a line a note
with its place in the source:

- a call put in place, with the routine and the depth;
- a local generator replaced by its value;
- a routine copied, and what the copy weighs;
- a call that got no copy because of the bound;
- for each routine, the loads forwarded, the stores and values deleted, the branches split and the brackets removed.

The last line counts the notes.

## How this is checked

| Check | What it holds |
|---|---|
| `make check-opt` | the dumps of `tests/opt`, and all own tests, with the modules and the library, on three engines |
| `tests/tools/slots-check.py` | no load of a dump reads a slot that some way reaches with nothing stored |
| `tests/tools/given-check.py` | the copies of the library's reductions, and the calls of routine values left |
| `tests/tools/inbody-check.py` | the calls of routine values left in bodies of the native text |
| `tests/tools/treecost-check.py` | the prologues of the copies of the library's tree |
| `tests/tools/copycost-check.py` | the copies of programs that ask for them without end |
| `tests/tools/cold-check.py` | routines that only fail |

### Goldens for one decision

| Golden in `tests/opt` | The decision |
|---|---|
| `afresh.a68` | what stands where a generator without a value stood |
| `known.a68` | routines known inside bodies |
| `copied.a68` | copies |
| `placed.a68` | what stands in place in a copy |
| `budget.a68`, `sites.a68` | the bounds, under smaller ones |
