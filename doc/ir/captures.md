# Captures: what bodies and routine texts take along

For whoever changes the effects analysis (`src/sema/effects.a68`), the coercion of captured values
(`src/sema/coerce.a68`) or the lowering of routine texts. The operations are in [the IR](../ir.md#operations).

## Values that a deterministic body captures

### They are parameters

A deterministic body is a unit of a `DPAR`, the body of a `DPAR FOR` or the clause of an `ASYNC`. What it applies from
outside becomes a parameter, in the order in which the effects analysis met it.

| Rule | What the body is given |
|---|---|
| C1 | the value |
| C2, for a variable | the value it refers to, taken by the creating task before the body starts |

The body of a `DPAR FOR` takes the control value first.

### The mode inside the body

There a captured variable has the mode of its value (Foundation 5.3.2b). So a slice of it is a slice of a value, and no
dereferencing follows. A use that needs the name is `E-EFF-1`.

A body inside a body takes the value from the one around it.

### Two passes apply one rule

`coerce.a68` gives the identifier its mode, and `effects.a68` records the captures. Change them together.

### The body of a future

It is a child of the program or module it stands in, not of the routine that creates it, because the future may outlive
its creator (Foundation 5.8).

The scope of the future is the newest one among its arguments (Foundation 2.13.8).

## Rows that are lent

A row that is taken as a value is copied. Where no program can tell the difference, the row is *lent*: the taker reads
the elements where the variable has them. The dump writes `lent` at the `deref`.

### Lent to the body of a `DPAR FOR`

A row variable is lent where all of this holds (`cap_lend`):

- the body only subscripts it: no trim, no question for its bounds, no handing on;
- no use stands in an `ASYNC` clause or a routine text;
- an element holds no name, row, routine or future.

### Why nobody can tell

- A subscript yields a value of its own. So the body hands the row to nobody who outlives the loop.
- The creator waits for the loop, also where it leaves the loop early.
- No other task has the name, and the bodies call pure routines only.

### When somebody may write meanwhile

| Who | When | Test |
|---|---|---|
| a C function marked `BLOCKING` that another constituent of a `PAR` clause has lent the row | at any time | `tests/run/lend_beside.a68` |
| the routine of a durable callback that lives, or whose call by a thread is not over | at a poll or a wait of the main thread | `tests/ffi/callbacks_write.a68`, `callbacks_let_go.a68` |
| the routine given to a call marked `BLOCKING`, called by a thread while the constituent is home for a callback | the same | `tests/ffi/callbacks_home.a68` |

So the compiled text asks at a lent `deref` whether there is one (`pa_writers`), and copies the row then. None of them can
begin while the loop or the call runs.

### Where nobody else can write

The text does not ask where the variable's own text alone writes it (`cap_lend_own`; the dump says `lent, its own`). That
is so where every use of the variable, of a slice of it or of its field

- reads it; or
- assigns to it, in no routine text, no format text and no constituent of a parallel clause inside the clause that
  declares it.

### Where the loop or the call stands

The loop or the call must itself stand in that text. A loop in a routine may outlive the variable: a callback waits at
its join, another is served there, and the program below them leaves the clause.

A use that hands the name on ends it: an actual parameter that is a name, an identity declaration, `read (v)`. So does a
declaration in the outermost range of a module, which another input or another object may write.

`tests/effects/lend_own.a68` holds the decisions, `tests/ffi/callbacks_own.a68` what they save.

### What is always copied

A row that a unit of a `DPAR` or an `ASYNC` clause captures.

### Lent to a call

A row variable that is an actual parameter is lent where all of this holds (`lent_arg`):

- the call names a routine declared with a pure routine text, outside the standard environment;
- the text only reads the parameter in place: subscripts, the standard `LWB`, `UPB` and `ELEMS`, or handing it on to a
  parameter that is read in place in turn;
- none of these uses stands in an `ASYNC` clause or a routine text;
- no parameter has a mode that holds a name or an unqualified routine;
- every other actual parameter is a denotation, a routine text or an identifier, not deprocedured.

A pure text assigns to no variable of the program, so nothing it reaches can change the row.

### A routine text beside the row

Of a routine text that is an actual parameter only the routine is made at the call.

That may take storage for what the text reads, so a collection may come while the row is lent. The row's variable holds
the elements.

### Where the decision shows

In no result. `pa68effects` prints it: `tests/effects/lend.a68`, `tests/effects/lend_call.a68`.

## The frozen environment of a pure routine text

### The problem

A future may hold a pure routine value and outlive what made it. So nothing that such a value reaches may lie in a frame
that ends, or in a slot that is ascribed again (Foundation 6.2.2).

### What is done

What the text applies from outside is taken when the text is elaborated. The values are the slots of a *capture
routine*, and the text's routine is its child. `capture` makes a frame of it on the heap.

Inside the text, a captured value is an ordinary `ld 1 slot`.

A text that applies nothing of the kind is an ordinary `closure`, a child of the program or module.

### Which texts are concerned

Those whose routine is a value somewhere: the ones that *escape*. A pure text does not escape where

- it is the source of an identity or operation declaration;
- everything that applies the declaration is a call;
- no `ASYNC` clause captures it;
- no text that escapes applies it.

A unit of a `DPAR` and the body of a `DPAR FOR` may capture it, because their creator waits. A text that does not escape
is an ordinary `closure`.

### What is not captured

What is *permanent*: declared in a range that is elaborated once, and held by no body between the declaration and the
text.

Such a range is the outermost one of the program or of a module laid out for the run, or a closed clause that stands
directly in one with no label before it.

### The scope

Freezing grants none. The value has the scope of its own necessary environ (Foundation 6.2.4), which is the age of the
frame.

### Routines made inside such a text

Such a routine has the scope of its own necessary environ too. Where that lies outside the text, its age cannot be read
there. So the capture routine has a slot for the age, behind the captured values.

### Texts that apply each other

The pure texts of one definition that apply one another (a recursive group, Foundation 6.2.3) share one capture routine,
with all their captures.

- Each member's value has a frame of its own, with the same contents.
- Inside the group, a member is the `closure` of its routine over the frame at hand, with its own age from a slot.

### Unqualified texts inside

A routine text inside a pure text or a body is a child of that text or body, never of anything outside it. What it
applies may be held there.

### Where the decision shows

In no result either. `tests/tools/captures-check.py` reads it from the IR of `tests/run/frozen_values.a68` in
`make check-ir`.
