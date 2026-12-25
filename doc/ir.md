# The typed intermediate representation

The front end hands every engine the same thing: a program in a typed intermediate representation, the *IR* (Foundation
7.3). The reference interpreter runs it. The C backend, the native backend and the interactive engine translate it.

This document is the reference for it.

## Where things stand

### In the sources

| File | What it does |
|---|---|
| `src/ir/ir.a68` | the definitions, the verifier, the dump |
| `src/ir/lower.a68` | the lowering: makes the IR of the analysed tree |
| `src/ir/opt.a68` | the optimiser |
| `src/ir/listing.a68` | the listing |
| `src/ir/vecsites.a68`, `src/ir/devsubset.a68` | what a device needs to know |

`pa68ir` prints the IR of a program.

### In the other documents

| Document | Subject |
|---|---|
| [Captures](ir/captures.md) | what bodies and routine texts take along, and [the frozen environment of a pure routine text](ir/captures.md#the-frozen-environment-of-a-pure-routine-text) |
| [Modules in the IR](ir/modules.md) | the two forms of a module, and the scope of what a module declares |
| [The optimiser](ir/optimiser.md) | `--opt`, and its account |
| [The listing](ir/listing.md#the-listing) | the IR with its source between |
| [What a device needs to know](ir/devices.md) | the table of sites, and which bodies a device can run |

## Units, instructions and routines

### A unit

It is three rows: the instructions, the routines, and the *extra* row, which holds lists of operands.

### An instruction

It has the fields `op`, `mode`, `a`, `b`, `c` and `node`.

- An instruction that defines a value has a mode, an index into the mode table.
- An operand is an earlier instruction of the same routine, a slot, a label or a place in the extra row. The operation
  says which.
- `node` is the node of the source it was made from (Foundation 7.1).

### A routine

It has the fields `kind`, `sym`, `node`, `first`, `count`, `nparams`, `nslots`, `mode` and `parent`. Its instructions
are the `count` ones from `first` on. The last of them leaves the routine: `ret`, `br`, `jump` or `stop`.

| Kind | What it is |
|---|---|
| `program` | the particular program |
| `module` | a module whose storage is laid out for the run |
| `routine` | a routine text, a module on the stack, or a bound that is a routine of its own |
| `dpar-unit`, `dpar-for-body`, `async` | a deterministic body |
| `par-unit` | a constituent of a parallel clause |
| `format-unit` | a unit in a format text: a parameterless routine (RR 10.3.4.1.2.c) |
| `capture` | the frozen environment of pure routine texts: slots without instructions |

## Frames and slots

### What a frame holds

Every activation of a routine has a frame of `nslots` slots, in this order:

1. the parameters;
2. what the routine's clauses declare: identities, variables, operators, and the identifiers of loops and conformity
   clauses;
3. temporaries.

The slot of a variable holds its name. The slot of an identity holds the value.

### The static chain

`ld depth slot` and `st depth slot value` reach the frame that many static links up. `parent` of a routine is the
routine that owns the text's necessary environ: the one the text stands in, or one further out.

### Static frames

The program and the modules laid out for the run have one frame each, in static storage. An engine reaches it by its
name. So nothing reads the static link of such a frame.

## Environs

### Brackets

A serial clause that declares something is *local* (RR 3.2.2.b). It stands between `enter` and `leave`. A frame starts
an environ too.

`loc` gives the new name the scope of the current environ. The names that `heap` makes are primal.

### Ages

Every environ has an *age*; a newer one has a larger age. The scope checks compare ages.

A label records how many brackets are open where it stands, so that a jump can close the others.

### Calls and formulas

A call or a formula has a bracket of its own only where a parameter or an operand generates locally (RR 5.4.3.2.a,
5.4.2.2). Without such a generator nothing could tell the difference.

- The primary of a call stands before the `enter`.
- The `leave` stands behind the call, and behind it the check of the yield, if one is needed.

`tests/ir/call_environ.a68` has every case.

### Environs without a bracket

These have an age and no bracket:

- the control of a loop (RR 3.5.2, step 1);
- an alternative of a conformity clause;
- a clause that has labels and declares nothing;
- the clause that invokes modules.

`env` makes the age. The lowering keeps it in a slot where a routine text has the environ as its necessary one.

### An age among the brackets

A file can keep a routine: an event routine, or a unit of a format. The age of its environ must then be among the
brackets while the environ runs, because the call of the routine asks for it.

So these get an *age entry* and a *copy entry* in the place of `env`:

- a clause of labels, where a text reaches a label;
- a loop, where such a routine applies its control;
- an alternative of a conformity clause, where such a routine applies its identifier.

The entries take an age and no storage, and their `leave` releases nothing. The dump writes `enter age`, `enter copy`
and `leave keep`.

## Scope checks

### When there is one

The scope analysis proves most conditions when the program is compiled. Where it cannot, the lowering writes a check.

| Instruction | What it asks |
|---|---|
| `check-scope value name` | the value is not newer than the name it is assigned to (RR 5.2.1.2.b) |
| `check-yield value` | the value is not newer than the current environ |

### Where yields are checked

- the yield of a clause (RR 3.2.2.a, 3.4.2.a);
- the yield of a call (RR 5.4.3.2);
- the value of a `DPAR` or a `DPAR FOR`, after its tasks have ended.

In an environ without a bracket, the check names that environ's age.

Without an age, the check reads the current environ. So it observes the bracket around it, as a local generator does.

### The yield is checked as it is yielded

The check comes before the coercions of the call. A name that is dereferenced at once, or a routine that is called at
once, is used behind the call, when what was local to it is gone.

A yield that is voided is not checked.

### The result of a future

The engine checks it when the body has ended: it may not be newer than the future (Foundation 2.13.8).

## Bounds that are routines

### Which ones

A bound in a mode declaration is a routine of its own where it

- declares something, has a loop or holds a routine text (RR 4.6.2.a);
- generates locally;
- applies its own mode again, directly or through other modes of the range.

### What counts as applying the mode again

What the elaboration of a generator reaches counts: a row's bounds and element, a structure's fields. A formal position
elaborates no bound, also behind `FUT`.

### What follows

Such a routine is made where the declaration is elaborated. So applying the mode before that fails, where a plain bound
would be elaborated. That is why no other bound is one.

## Operations

In the tables, `a`, `b` and `c` are the operands, and *list* is a list in the extra row.

### Values and names

| Operation | Yields | Operands |
|---|---|---|
| `const` | a plain value | `a` the symbol of the denotation, `b` its size: the number of `LONG`s, negative for `SHORT`; for a truth value `a` is 1 for `TRUE` |
| `nil`, `skip` | the nil name, an undefined value | |
| `ld` | the value of a slot | `a` depth, `b` slot |
| `st` | nothing | `a` depth, `b` slot, `c` value |
| `loc`, `heap` | a new name | `a`, `b` list of bounds, a lower and an upper one for each dimension, 0 for a default one; for `heap`, `c` is 0, or the [site](#sites-of-vec-generators) of a `VEC` generator |
| `assign` | the name | `a` name, `b` value (RR 5.2.1.2.b, with bounds and flexibility) |
| `identity` | a truth value | `a`, `b` names; `c` is 1 for `IS` and 2 for `ISNT` |
| `snapshot` | the value referred to | `a` name |

### Sites of `VEC` generators

Site k is the k-th vector generator or sample generator in the order of the unit's text. The dump writes `vec site k`.

### Coercions

| Operation | Operands |
|---|---|
| `deref`, `deproc`, `widen`, `unite`, `rowed`, `relax` | `a` the value; for `deref`, `b` = 1 marks a row that is [lent](ir/captures.md#rows-that-are-lent) |
| `void` | `a`: elaborated and dropped |

### Rows and structures

| Operation | Yields | Operands |
|---|---|---|
| `select` | a field, or its name | `a` structure or name, `b` index of the field |
| `slice` | an element or a part, or its name | `a` row or name; `b`, `c` list of indexers: `1 value` for a subscript, `2 lower upper at` for a trimmer, 0 where a part is left out |
| `display` | a row or a structure | `a`, `b` list |
| `splice` | a row | as `display`, but an element that is itself such a row is put in piece by piece |
| `straighten` | a row of a transput union | `a` a row or structure, `b` = 1 where it is a name (RR 10.3.2.3); one that is `NIL` fails |
| `lwb`, `upb`, `elems` | an integer | `a` row or name, `b` the dimension or 0 |

### Unions

| Operation | Yields | Operands |
|---|---|---|
| `conforms` | a truth value | `a` united value; the mode is the alternative's: a constituent, or a union of constituents |
| `unwrap` | the constituent | the same |

### Routines and calls

| Operation | Yields | Operands |
|---|---|---|
| `closure` | a routine value | `a` routine; `c` = 4 * up + how; `b` an age or 0 |
| `capture` | a routine value over a new frame on the heap | `a` a child of a capture routine; `b`, `c` list: the age that is the scope, then the values of the slots in order |
| `call` | the yield | `a` routine value; `b`, `c` list of arguments |
| `hole` | the yield | `a` symbol of an intrinsic (`NEST PA68 "..."`); `b`, `c` list of arguments |
| `ret` | nothing | `a` value, or 0 |

### The static link and scope of a `closure`

The link is the frame `up` links above the current one. The scope is the age `b` where that is not 0. Otherwise `how`
decides:

| `how` | The scope |
|---|---|
| 0 | the age of that frame |
| 1 | the current environ |
| 2 | primal |

### The order of a call

The instructions of the primary come before those of the arguments (`spec/manifest.md`, section 6).

One case is different: an identifier that is not coerced, and whose declaration is surely elaborated, is loaded behind
the arguments.

### Intrinsics

A routine of the standard prelude whose body is a hole is called by `hole` directly, where the call names it. Its
routine value exists for other uses.

### Control

| Operation | Operands |
|---|---|
| `label` | `a` number, `b` how many brackets are open |
| `br` | `a` label |
| `brfalse` | `a` condition, `b` label |
| `brcase` | `a` integer; `b`, `c` list of labels: goes to the `a`-th, or on where there is none |
| `jump` | `a` how many routine frames to leave, `b` label there |
| `stop` | the end of the program |
| `assert` | `a` condition |
| `fail` | `a` class |
| `nop` | none |

### The classes of `fail`

| Class | The failure |
|---|---|
| 1 | `F-scope`: a jump into the prelude of a module that is done |
| 2 | `F-undefined-value`: an application before its declaration is elaborated; `b` is the symbol, `c` is 1 for an identifier and 2 for an operator |

### Loops

| Operation | Yields | Operands |
|---|---|---|
| `loop-test` | whether the control value is within the loop (RR 3.5.2) | `a` control, `b` by, `c` to |
| `loop-more` | whether another turn follows, without overflow | the same; `c` is 0 without `TO` |
| `loop-step` | the next control value | `a` control, `b` by |

Within the loop is

- a control of at most `to`, where `by` is positive;
- one of at least `to`, where `by` is negative;
- any control, where `by` is 0.

### Environs and checks

| Operation | Operands |
|---|---|
| `enter` | `a` first slot and `b` number of the slots declared; `c` 0 a bracket, 1 an age entry, 2 a copy entry |
| `leave` | `a` 0 releases local storage, 1 does not |
| `check-scope`, `check-yield` | see [Scope checks](#scope-checks) |
| `env` | yields an age: `a` 0 the current environ's, 1 a fresh one, 2 that of the frame `b` links up |

### Tasks

| Operation | Yields | Operands |
|---|---|---|
| `spawn` | a child task, not started | `a` routine; `b`, `c` list of arguments |
| `dpar` | a row or structure of the results | `a`, `b` list of tasks (Foundation 5.11.2) |
| `dpar-for` | a row | `a` routine; `b`, `c` list: from, by, to, then the captured values |
| `task-index` | nothing | `a` the turn that a piece of the loop is at |
| `elem-put` | nothing | `a` the storage of the result, `b` index from 1, `c` value |
| `async` | a future | `a` routine; `b`, `c` list of arguments |
| `await` | the value, or the failure | `a` future |
| `par` | nothing | `a`, `b` list of routines |

### Calls of C

| Operation | Yields | Operands |
|---|---|---|
| `foreign` | the result | `a` symbol of a C function (`NEST C "..."`); `b`, `c` list of arguments |
| `foreign-object` | the name of a C object, or its value now | `a` its symbol; `b` 0 the name, 1 the value |
| `lend-row` | nothing | `a` a name of a row, `b` the argument, `c` 0 before the call and 1 behind it |
| `c-clean` | nothing | `a` the name of a C object, whole |
| `callback` | a C function pointer | `a` the routine; `b` what C receives while a jump or a failure waits, 0 for zeros; `c` see below |

`spec/foreign_interface.md` defines what they mean. The verifier refuses a mode that has no C type.

### `foreign`

Every operand is passed by the C type of its mode. The routine that a C hole yields consists of this one call. A call of
an identifier declared as a hole is the instruction in place.

### `foreign-object`

Its name has the primal scope. No engine may assume that the value stays: C code changes it.

### `lend-row`

It stands before a `foreign` whose argument `b` is a name that the call itself takes out of the row `a`, for every mode
of element. The call then lends the whole row.

- Bytes of an element that are no value, such as padding, become zeros before the call. The compiled engines do this.
- Behind the call, and behind `blocking end` where there is one, a truth byte that is neither 0 nor 1 becomes 1.

Only other marks and the hole `blocking begin` stand between such a mark and its call.

### `c-clean`

It stands behind an assignation to a C object, or to a part of it that is written as a selection from the object's
identifier.

The bytes of the object that are no value become zeros. It is written only where the mode has such bytes.

### `callback`

| `c` | What it makes |
|---|---|
| 0 | a pointer that the next `foreign` takes; it ends with that call |
| above 0 | a durable one, for a routine of the mode `c` |
| -1 | nothing: it releases a durable one |

## The verifier

### What it checks

- An operand is an earlier instruction of the routine that defines a value, and no required operand is missing.
- Slots lie in the frame, and lists in the extra row.
- `deref` and `assign` act on names.
- Branches go to labels of the routine, and a `jump` to a label of the unit.
- A `closure` names a routine.
- A `capture` names a child of a capture routine, and gives a scope and a value for every slot.
- A capture routine has no instructions, and is a child of the program or of a module.
- Every instruction that defines a value has a mode, and every other routine ends in a transfer.

Engines rely on this, and transformations keep it (Foundation 7.3).

### The shape of an operation

`shape_of` says for every operation which operands name values. The verifier, the optimiser and the native backend all
go through it (`remap_operands`, `visit_operands`, `operand_places`, `operand_values_by`), so they cannot disagree.

A new operation needs its shape, its name and its text in the dump, all in `src/ir/ir.a68`, and a handler in every
engine.

## How this is checked

| Check | What it holds |
|---|---|
| `make check-ir` | the IR of the programs of `tests/ir`, line by line, and which texts are frozen |
| `make check-self` | that the compiler's own sources lower to IR the verifier accepts |
| `make check-opt` | the optimiser's results, on the dumps and on three engines |
| `tests/tools/listing-check.py` | the listing, by a second reading of its rule |
| `tests/tools/devtext-check.py` | which bodies a device can run |
