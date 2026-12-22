# The PA/68 typed intermediate representation

The front end (lexer, parser, modes, identification, mode analysis, scope analysis, effects)
ends in a typed IR (Foundation §7.3). Every engine consumes it: the reference interpreter
(E1), the C backend (E2) and the native backend (E3). This document is the normative reference
for the representation; `src/ir/ir.a68` holds the definitions, the verifier and the dump,
`src/ir/lower.a68` produces it, `pa68ir` prints it.

## Shape

An IR unit is three rows: instructions, routines and the *extra* row of operand lists.

```
INSTR   = (op, mode, a, b, c, node)
ROUTINE = (kind, sym, node, first, count, nparams, nslots, mode, parent)
```

An instruction that defines a value has a mode (an index into the mode table); operands
`a`, `b`, `c` are indices of earlier instructions of the same routine, slot numbers, label
ids or offsets into the extra row, depending on the operation. `node` is the source node
the instruction was lowered from (every instruction keeps its source attribution, §7.1).

A **routine** is the program (`rk program`), a prelude module body (`rk module`), a routine
text (`rk routine`), a deterministic body — `DPAR` unit, `DPAR FOR` body or `ASYNC` clause
(`rk dpar unit`, `rk dpar for body`, `rk async`), a `PAR` unit (`rk par unit`), a unit of a
format text (`rk fmt unit`: a parameterless routine, RR 10.3.4.1.2.c) or the frozen environment
of pure routine texts (`rk capture`: slots and no instructions, see below). Its
instructions are `first .. first + count - 1`; the last one is `ret`, `br`, `jump` or `stop`.

## Frames, slots and environs

Each activation of a routine has a **frame** of `nslots` slots: the parameters first
(`1 .. nparams`), then the identifiers declared in the routine's clauses (identity and
variable declarations, operators, loop and conformity identifiers), then temporaries. A
variable's slot holds its name (the location created by `loc` or `heap` at the declaration);
an identity's slot holds the ascribed value. `ld depth slot` and `st depth slot value` reach
the frame `depth` static links up: `parent` of a routine is the routine whose frame the
static link points to (the frame of the routine that owns the routine text's necessary environ: the routine it stands in, or one further out).
`depth` names a routine, the one so many parents up; the engines reach its frame by the chain where it is an
activation and by its name where it is static storage (the program's routine, a module's of the static form: elaborated
at most once in a run, M2c-1), and never walk through a static frame (its parents are static too): so the static link of
a static frame is read by nothing (M3b).

Deterministic bodies take their captured values as parameters, in the order the effects
pass recorded them (C1 the value, C2 the name dereferenced once at initiation, which the
creating task performs before `spawn`, `async` or `dpar for`). Inside the body the
captured identifier is that parameter, and it has the mode of the value: the coercion pass
gives a variable captured under C2 its value's mode there (Foundation 5.3.2b), so a slice,
a trim or a selection of it is of a value and no dereference follows; a use that needs the
name is `E-EFF-1`. The effects pass records with every capture the mode of the value the
body holds, and a body inside a body takes the value from the body around it.
A row variable that the body of a `DPAR FOR` takes under C2 is *lent* where no program can
tell (X82, `cap_lend` in `effects.a68`; `deref` with b = 1, "lent" in the dump): the body
gets the row as the variable has it, its descriptor and no copy of the elements. The
rule: every applied occurrence of the variable inside the body is the primary of a slice
whose indexers are all subscripts, in no `ASYNC` clause and no routine text, and an
element holds no name, row, routine or future. Then the body can hand the row to nobody
who outlives the loop (a subscript yields a value of its own), and nobody assigns to the
variable while the loop runs: its creator waits for it (at the join, and where it leaves
before the join it waits for the units it has begun), no other task has the name, and the
bodies run pure routines only. One thing else can write: a C function that may wait
(`NEST BLOCKING C`), which runs beside the program on a helper thread while the other
constituents of its `PAR` clause go on, and which another constituent may have lent the
row. So the compiled text asks at a lent `deref` whether such a function is out
(`pa_calls_beside` in `rt/c/pa68par.c`) and takes a copy then, as before; none can begin
while the loop runs, since its creator is in the loop and a body calls no such function
(`tests/run/lend_beside.a68`, found by the review). The units of a `DPAR` and an `ASYNC`
clause take a copy, as does every body that hands the row on, trims it or asks its bounds.
The same holds at a call (X83, `lent_arg` in `effects.a68`): an actual parameter that is a
row variable is lent to the routine called where the routine is known (the primary is an
identifier of a routine declared with a routine text that is pure and no part of the
standard environment), its text only reads the parameter in place (subscripts, the
standard `LWB`, `UPB`, `ELEMS`, and handing it on, as it is, to a parameter of such a
routine that is read in place in turn; in no `ASYNC` clause and no routine text), no
parameter of the routine has a mode that holds a name or an unqualified routine, and every
other actual parameter is an identifier that is not deprocedured or a denotation. A pure
text applies no variable and calls pure routines only, so nothing the routine reaches can
assign to the row, and it can hand the row to nobody who outlives the call. The library's
`map_real` and `sum_real` are of that form. `pa68effects` says where a row is lent to a
call (`tests/effects/lend_call.a68`).
`DPAR FOR` bodies take the control value first. The body of a future (`rk async`) is a
child of the program or the module it stands in, not of the routine that creates it:
everything it applies from outside is one of its parameters or a declaration of a module,
and the future may outlive its creator (Foundation 5.8). `async` takes the body's static
link from the routine's parent and gives the future the newest scope among its arguments
(2.13.8).

**The frozen environment of a pure routine text** (Foundation 6.2.2). A pure routine value
may be held by a future, and a future may be left behind by what created it; so nothing such
a value reaches may lie in a frame that ends or in a slot that is ascribed again. A pure text
whose routine is never a value is not concerned and is a `closure` like any routine text: it
is the source of an identity or operation declaration, every applied occurrence of what it
declares is a call, no `ASYNC` clause captures it (a unit of a `DPAR` and the body of a `DPAR
FOR` may: their creator waits for them, and a future made in them that could take the text
along is an `ASYNC` clause capturing it in turn), and no pure text that is itself a
value applies it (the lowering computes the texts that *escape* as the least set closed
under "what an escaping text applies escapes"). What an escaping pure
text applies from outside is captured when the text is elaborated, unless it is
*permanent*: declared in a range that is elaborated once (the outermost range of a module
whose storage is laid out for the run or of the program, or the range of a closed clause
standing directly in such a range with no label before it) and held by no body between the
declaration and the text. The captured
values are the slots of a **capture routine** (`rk capture`), a child of the program or the
module the text stands in; the text's routine is the capture routine's child, so inside the
text a captured value is an ordinary `ld 1 slot`. `capture` makes a frame of the capture
routine on the heap, stores the values and yields the routine over that frame; the frame's
age is the scope of the value, which stays that of the text's necessary environ (6.2.4:
freezing grants no scope). A routine made inside such a text has the scope of its own
necessary environ, as anywhere; where that environ lies outside the text, its age cannot be
read where the routine is made (the text runs over its frozen environment, not over the frames
it was made in), so the capture routine has a slot for it behind the captured values, filled
with the age when the text is elaborated. A text that applies nothing of that kind is a `closure` and a
child of the program or the module, as before. The pure texts of one defining list that
apply one another (a recursive closure group, 6.2.3) share one capture routine with the
union of their captures; inside the group a member is the `closure` of its routine over the
environment at hand (link 1), with the scope of the member's own necessary environ (the
frame's age is the scope of whichever member's value was called, which may be newer: the age
is kept in the frame like those of the routines made inside a text), so the group has no
internal slots, and each member's value has a frame of its own with the same contents. An unqualified routine
text inside a pure text or a deterministic body is a child of that text's capture routine,
of the text or of the body, never of anything outside them: what it applies may be held
there.

**Environs are explicit.** A serial clause with declarations (a *local* clause, RR 3.2.2.b)
is bracketed by `enter` and `leave`; frames start an environ too. `loc` tags the new name
with the current environ; `heap` names are primal. The dynamic checks compare environ ages:
`check scope value name` (RR 5.2.1.2.b, inserted where the scope analysis could not prove
the condition) and `check yield value` (the value may not be newer than the current
environ: clause yields, RR 3.2.2.a and 3.4.2.a, yields of calls, RR 5.4.3.2, and the value of a `DPAR` or a
`DPAR FOR` after its tasks have ended, since what a task's own frame holds cannot leave it; inside an environ that has no bracket
the check names that environ's age as its second operand). The result of a future is checked by the engine
when the body has ended: it may not be newer than the future (Foundation 2.13.8). A label records the
environ depth at its position so that a jump restores it.

A call or a formula has a bracket of its own where one of its parameters or operands generates
locally (RR 5.4.3.2.a, 5.4.2.2: they are elaborated in an environ established around that of the
call). The primary of a call is elaborated in the environ around, so its instructions stand
before the `enter`; the `leave` stands behind the call, and behind it one `check yield` where the
scope pass could not show that the yield is old enough. Calls and formulas without such a
generator have no bracket: nothing in them could tell. `tests/ir/call_environ.a68` has each
case. The check is made of the yield as it is yielded, before the coercions of the call: a name
that is dereferenced at once, a routine that is called at once, is used behind the call, and
what is local to the call or to the routine called is gone then (RR 5.4.3.2.a requires it of
the yield; only a yield that is voided is not checked). A bound of a mode declaration with a local generator is a routine of its own, as one that
declares or loops (RR 4.6.2.a): its frame is that environ. So is a bound whose generators lead
back to its own mode declaration (X188: through what generating elaborates, a row's bounds and
element and a structure's fields, to the modes of the same range and their plain bounds; a formal
position elaborates no bound, the declarer after `FUT` included: X225b): the mode is applied inside its own bound, and the recursion is the
run's. No more bounds than these: a routine bound is made where its declaration is elaborated, and
an application before that fails (D80) where the Report elaborates a plain bound.

**Modules on the stack (M2c-2).** A module that an access clause invokes where it cannot be
elaborated once (in a routine, a loop, behind a label, in a module's text, a second time), a
module invoked together with one, and a module that a clause inside such an invocation invokes
(a static module is invoked by the program's own routine only), is no `module`
routine with a frame for the run but an ordinary routine, a child of the last static unit
before it: `M (imports..., continuation)`. It elaborates its prelude, calls the continuation
with the declarations of its outermost range that are applied outside its text, and
elaborates its postlude when the continuation has returned, all inside the environ of the
prelude. The access clause that invokes `U1 .. Uk` is a chain of continuation routines, each a
child of the one before and the first of the routine the clause stands in; the i-th has the
declarations of `Ui` as its parameters and calls the next module, the last is the enclosed
clause and stores what it yields into a slot of the routine the clause stands in, where the
yield is checked against the environ around. A declaration of such a module is therefore a
parameter slot on the static chain, and the imports of a module are the declarations of other
such modules that its text applies, handed on by its caller; an access clause applies the
imports of the modules it invokes where it stands, so a module whose text invokes takes them
itself, and a routine text with such a clause needs the environ they are in. The scope pass
makes these lists (`find_imports`, in the scope result) and the lowering reads them. A module
declared in a range (M2d) is such a routine too, defined when the routine its declaration stands
in is prepared and a child of that routine: its text, and every access clause of the range,
reach the declaring environ by the static chain (`tests/ir/localmod.a68`). A module declared with
`PUB` has a slot in the routine of the module around it, which holds its routine (made over that
invocation) and is handed to the accessors like everything that module publicizes: an access
clause outside the outer module's text calls the value it was handed (`tests/ir/pubmod.a68`). The passes name a
module by one index (`module_nodes` in the compilation module: a packet's module by its unit,
then those declared in ranges) and resolve a module call by one rule (`named_modules`: the
nearest range around the call that declares the indication, else a packet's); both are parts of
`module_facts` there, which a pass calls once for all it needs to know of the modules. No
instruction and no engine knows of this; `tests/ir/stackmod.a68` shows the routines. The postlude is noted as pending while the
continuation runs (for `fin`), in the prelude's list (`rt/prelude/modules.a68`), with a number
that grows and with the *strand* that noted it: the program is strand 0 and every constituent
of a parallel clause is a strand made under the one that elaborates the clause, where a module
on the stack has a postlude (elsewhere nothing of this is written). The lowering writes the
calls that say which strand runs: at the beginning and the end of a constituent, behind the
parallel clause and behind a `DOWN` (the places where a strand waits and others run), and at
a label in a routine, where the clause of the label has kept its strand and the number of the
last postlude noted when it was entered: what that strand or a strand under it has noted since
is left behind by the jump. In the program's own routine the number pending at a label is
known from the text.

**The scopes of what modules declare** (Companion M 3.4 (5); M2e). Both forms of a module have
the scope of their invocation: the outermost range of a module whose storage is laid out for
the run is the environ of its frame, which the engines give a fresh age where the module is
invoked (it stays without a bracket: what it declares lives for the run), and the access clause
that invokes it is an environ without a bracket, whose age, where a text needs it, is that of
the frame of the module it invoked last. A bound of a mode of a module on the stack that is a
routine of its own is handed to the continuation behind the exported declarations (one `PROC
INT` each, where an actual declarer outside the module's text reaches it). A routine text whose
necessary environ is an access clause (it applies, of what is newer than the clause, only what
the clause's modules declare) and that may outlive the enclosed clause (`outlives` in the
prepass: for a pure text X40's rule above; for another, not when it is called where it stands,
handed as it is to a known routine whose parameter is only called, kept by a variable of the
enclosed clause that is only called, or declared and only called; a parameter handed on counts as
a value, so one pass over the identifiers and one over what is handed decide it; a text inside a
deterministic body of the clause is the body's) has the scope of the
newest invocation among the modules whose
declarations it applies: the age a module on the stack hands its continuation behind the bounds
(`needs_age`: where some such text applies what the module declares). Laid out for the run, the
modules of one clause have one age, the clause's, and a text of the clause has it whatever it
applies (no capture, no analysis). On the stack such a text that is no pure text is the child of a capture routine,
whose parent is the routine the clause stands in: its slots are what the text applies of the
modules (declarations, bounds, ages) as the continuations have them, and `capture` makes its
frame where the text is elaborated, so the routine may outlive the enclosed clause and be called
by the module's postlude (`tests/mod/text_scope.a68`). In the text of a module laid out for the
run, what a module invoked by its head declares is of that module's own environ (`seen` in
`scope.a68`): a routine text over it alone is that module's, and that module may keep it
(`tests/mod/static_head.a68`). The modules one access clause invokes for the run, its heads'
included, have one scope (LB 3.6.2.c): every one after the first takes the age of the first's
frame where it is invoked (`age_from` of the routine, which the three engines read in the
module's prologue), so that a text over the accessing module may be kept by the other one too
(`tests/mod/static_head_own.a68`, `static_one_scope.a68`). On the stack
such a declaration is a parameter of the accessing module's routine, and a text over it has that
module's scope: the stricter case of `spec/modules.md` section 10.

## Operations

| op | defines | operands |
|---|---|---|
| `const` | a plain value | `a` symbol of the denotation text, `b` size (number of LONGs, negative for SHORTs); BOOL: `a` = 1 for TRUE |
| `nil`, `skip` | the nil name / an undefined value of the mode | |
| `ld`, `st` | the slot value / — | `a` depth, `b` slot, `c` value (st) |
| `loc`, `heap` | a new name of the mode | `a` extra first, `b` count: the bound values (lower, upper per dimension, 0 = default); `heap`'s `c`: for a `VEC` generator its site, the unit's k-th vector generator or sample generator in the order of the text (`pa68ir` writes `vec site k`; 0 for `HEAP`, X156), which no engine reads yet |
| `deref`, `deproc`, `widen`, `unite`, `rowed`, `relax` | the coerced value | `a` |
| `void` | — | `a` (elaborated, discarded) |
| `select` | field value or subname | `a` structure or name, `b` field index |
| `slice` | element/subrow value or subname | `a` row or name, `b` extra first, `c` count; each indexer is `1 value` (subscript) or `2 lower upper at` (trimmer, 0 = omitted) |
| `assign` | the name | `a` name, `b` value (RR 5.2.1.2.b with flexibility and bounds checks) |
| `identity` | BOOL | `a`, `b` names, `c` 1 is / 2 is not |
| `display` | a row or structure | `a` extra first, `b` count |
| `closure` | a routine value | `a` routine; `c` = 4 · up + how: the static link is the frame up links above the current one, that of the routine that owns the text's necessary environ (RR 7.2.2.c), whose child the routine is; its scope: the age `b` when not 0, else primal (how 2), the current environ (how 1) or that frame's (how 0) |
| `call` | the yield | `a` routine value, `b` extra first (arguments), `c` count. The lowering puts the primary's instructions before the arguments' (manifest 6, S4; X161), but for an identifier of a value that is not coerced and whose declaration is surely elaborated, which is loaded behind them |
| `hole` | the yield | `a` symbol of the hole name (`NEST PA68 "…"`, an intrinsic of the catalogue), `b`, `c` arguments |
| `foreign` | the yield | `a` symbol of a C function's name (`NEST C "…"`), `b`, `c` arguments: a call by the platform's C convention, every operand by the C type of its mode (`spec/foreign_interface.md` §3.1; the verifier refuses a mode without one). The routine a C hole yields consists of this call on its parameters; a call of an identifier declared as a hole is this instruction in place |
| `foreign-object` | `REF M` or `M` | `a` symbol of a C object's name (`&` before it or not); `b` = 0: the name of the object, of the primal scope; `b` = 1: its value now. `M` has a C type (the verifier refuses another). No engine may assume the value stays: C code changes it |
| `lend-row` | — | `a` a name of a row, `b` the argument; the mode is the elements'; `c` 0 before the call, 1 behind it (where the elements hold truth values: every truth byte of the row is made 1 where it is neither 0 nor 1, X153; behind `blocking end` where the call has the bracket). Before a `foreign` whose actual parameter `b` is a name that the call itself takes out of that row, for every element mode: the call lends the whole row (`spec/foreign_interface.md` §3.1, §12). Where the element's mode has bytes that are no value (padding, the six bytes behind a long real), the compiled engines make them zeros in every element; the reference engine lends the whole row by it (X153). Only other marks and the hole `blocking begin` stand between a mark and its call (the verifier holds it) |
| `c-clean` | — | `a` the name of a C object, whole; the mode is the object's. Behind an assignation to the object or to a part of it whose destination is written as the identifier of the object's name or a selection from it, where the mode has bytes that are no value: they become zeros (`spec/foreign_interface.md` §2.1, §12; X153) |
| `ret` | — | `a` value (0 for void) |
| `label`, `br`, `brfalse`, `brcase` | — | label ids; `brcase a b c`: branch to the `a`-th label of the list, fall through otherwise |
| `jump` | — | `a` number of routine frames to unwind, `b` label id in that routine |
| `stop` | — | the standard postlude's label |
| `lwb`, `upb`, `elems` | INT | `a` row or name, `b` dimension value or 0 |
| `check scope`, `check yield` | — | see above |
| `spawn` | a logical child task, not started | `a` routine, arguments `b`, `c` |
| `dpar` | the row or structure of the children's results | `a` extra first (tasks), `b` count; selection and cancellation per Foundation 5.11.2 |
| `dpar for` | a row | `a` routine, `b` extra first: from, by, to, then the captured arguments; `c` count |
| `async` | a future | `a` routine (a child of the program or a module), arguments |
| `capture` | a routine value | `a` routine, a child of a capture routine; `b` extra first, `c` count: the scope (an age), then the values of the capture routine's slots in order. A new frame of the capture routine on the heap, its link the frame of that routine's parent, its age the scope |
| `await` | the memoised value, or the propagated failure | `a` future |
| `snapshot` | the value referred to | `a` name |
| `par` | — | `a` extra first (routines of the constituents), `b` count |
| `assert` | — | `a` BOOL |
| `fail` | — | `a` failure class; for class 2 (an application before its declaration is elaborated) `b` the symbol of the identifier or the operator, `c` 1 an identifier, 2 an operator: the failure names it (X153) |
| `enter`, `leave` | — | environ brackets of a local clause; `enter` `c` 1 an age entry and 2 a copy entry, `leave` `a` 1 a leave that releases nothing: the entries of an environ without storage that a routine a file can keep needs, so that its age is among the brackets while it runs: a clause of labels whose label a text reaches, a loop whose control, an alternative of a conformity clause whose identifier an event routine or a unit of a format applies (the dump says `enter age`, `enter copy`, `leave keep`) |
| `loop test` | BOOL | `a` control, `b` by, `c` to (RR 3.5.2: by > 0 → control ≤ to; by < 0 → control ≥ to; by = 0 → TRUE) |
| `loop step` | INT | `a` control + `b` by |
| `conforms` | BOOL | `a` united value, mode: the alternative's mode (a constituent, or a union of constituents) |
| `unwrap` | the constituent | `a` united value, mode: the alternative's mode |
| `env` | INT, the age of an environ | `a` 0: the current environ's; 1: a fresh age, for an environ that has neither a bracket nor the entries of `enter` (that of a loop's control, RR 3.5.2 Step 1; a conformity alternative; a clause that only has labels); 2: the age of the frame `b` static links up (the scope `capture` is given where `closure` would say "that frame's"). The lowering keeps the age in a slot when a routine text has the environ as its necessary environ and a newer local environ lies between, or the environ has no bracket |

Standard-prelude routines whose body is a hole are called through `hole` directly when
the callee is statically known; their routine values (`closure`) exist for first-class use.

## Verifier

`verify` checks: operand indices are earlier value-defining instructions of the same
routine and no required operand is missing, slots lie within the frame, `deref` and `assign` act on
names, lists lie inside the extra row, branches target labels of the routine (a `jump` a label anywhere
in the unit), closures name routines, a `capture` names a child of a capture routine and gives a scope and
one value for each of its slots, a capture routine has no instructions and is a child of the program or a
module, every value-defining instruction has a mode, and every other routine ends
in a transfer. Which operands of an operation name values is the operation's *shape* (`shape_of`,
`sh_…` in `IR`): the verifier checks through it, the optimiser remaps through it (`remap_operands`)
and the native backend counts uses through it (`visit_operands`), so the three never disagree on an
operand. Engines may assume these invariants; transformations must preserve them (§7.3).

## Optimiser

`src/ir/opt.a68` (module `OPT`, `optimise (unit, modes, symbols, level)`, selected by `--opt` in `pa68c`,
`pa68run` and `pa68ir`) rewrites a unit without changing the operation set, so every engine consumes
the result: inlining of small known routines (`inline_calls`: the callee's instructions copied into
the caller with fresh slots, labels and lists, outer-frame accesses rebased by the static-link distance,
an environ bracket when the callee creates names; recursive over the copied body's own calls to the
processor record's depth; a body up to a third of the budget at every site, a larger one inside loops or
while its copies stay within the growth bound; never a routine that fails on its only path, X121: no branch and the
hole of a failure of the transput, as `pa68_undefined` and the prelude's message for a write the system refused, a
cold path whose values, copied, join the frame of the routine that holds them and are cleared at every call of it;
`tests/tools/cold-check.py` reads the decision from the native text), branch splitting of pure conjunctions, forwarding and promotion of frame slots to the values stored in them, deletion of unused
pure values and of stores no load reaches, elision of environ brackets nothing observes (what stands inside the age
and copy entries of a clause of labels observes the bracket around them, and the entries stay: X237), and a
compaction that renumbers the instructions. The drivers run `verify` over the result. The optimiser's
rewrites rest on the SSA property of values (an instruction defines its value once, the slot of the
value holds its last elaboration) and keep the verifier's "earlier instruction" rule.
`remap_operands` (in `IR`, with the shape table) applies a function to every operand of an instruction that
names a value, by the operand shape of its operation; the native backend uses it for its use counts. A pure routine
calls no routine it is given (D116), so the pure callers (the optimiser's `routine_code`, the native emitter's
`emit_chunk`, `fresh_for_call`) take the same traversal from `operand_places` (the places, the list row as a name) and
`operand_values_by` (the values, the list row through a pure reader) and do the work in a loop of their own (X205). The passes work on one
routine at a time, on a copy of its code in local numbering with its own list row (`copy_instr_from`),
and the unit is assembled from the codes in routine order. The map is a deterministic loop (`[] Code codes =
DPAR FOR r TO nr DO routine_code (r) OD`) over a `PURE PROC` whose free dependencies are the unit's rows and the
mode facts as plain rows (canonical index and kind per mode): the runtime runs its bodies in parallel once it has
workers, the neutraliser runs it serially under ga68. Design and measurements:
`plan/x_design.md`, `doc/native.md`.

**A routine known where a body takes it (X84).** A deterministic body holds what it applies from
outside as parameters, a routine that is named outside and called inside among them, so that call
was the call of a routine value and nothing copied the routine in place. The inliner knows two
things more. (1) A body (of a `DPAR FOR`, a unit of a `DPAR`) is made in one place; where the
argument there is a routine known there (a `closure`, or a slot stored once with one, which is what
`PURE PROC f = ...` is), the body's parameter is that routine, and a call of it in the body is
copied in place like a call of the declaration (bodies in bodies: to a fixpoint). The body is the
child of the routine that makes it, which waits for it, so the frame the routine was made over is
found from the body where it is found from its maker; the front end has seen to it that the
declaration is complete when the body starts (`E-CAP-5`). The body of a future is left alone.
(2) A routine that hands a routine parameter on to a body it makes (the library's `map_real`) is
called with a routine that is known at the call, while in the routine itself the parameter is
whatever its callers give. Such a call calls a **copy** of the routine, made with copies of its
bodies for the routines given (one copy for a routine and what it is given), in which the
parameter is that routine. The copy is the child of the routine whose frame lies deepest, seen from
the call, among the frame the routine was made over and the frames the routines given were made
over, so that all of them lie on its static chain; what the routine reaches through its static link
lies that many frames further up in the copy and its bodies, and nothing else differs. Copied are
routines whose instructions, and those of their bodies, name a frame through a slot only and no
routine but the bodies they make: not one with a routine text or a frozen pure text of its own
(`closure`, `capture`), a future, a parallel clause or a jump out of it; and only for a routine
given that is short enough to be copied in place, for a parameter the routine hands to a body
itself. The copies stand behind the routines the lowering made and have no name; `pa68ir` shows
them as `routine N routine copied from LINE:COLUMN` (the place of the routine's text), those that
the routines it shows call or make (X90: the copies made for the calls of modules among each other
are no part of a program's dump). Where every
call of a locally declared routine gets a copy, that routine's own `closure` and the load of its
age are gone from the routine that declares it: a copy is only ever called. Its closure is made at
the call, with the primal scope, and observes no environ: an environ bracket that is elided around a
call of the routine is elided around the call of its copy.

*What a routine was given stays known where it is put in place (X90).* The inliner tells the text it
writes in the place of a call which routine each argument is, where that is known at the call, and
how far above the frame of the routine being rebuilt it was made. In the text a parameter that is
such a routine is that routine: a call of it is copied in place in turn (a short routine that calls
the routine it is given leaves no call), and a call that stays a call asks for the copy of its
routine as a call in a routine does. So `PURE PROC doubled = ([] REAL r) [] REAL: map_real (r, f)`,
put in place where it is called, calls the copy of `map_real` for `f`, and so does a short routine
that takes the routine as a parameter and gives it on.

*A copy for a parameter that is called or given on (X90).* A routine is copied for a known routine
at a parameter that it hands to a body (X84), and for a simple routine (no range and no name of its
own) at a parameter that it calls itself or that it gives to a known routine at a parameter that is
wanted there in turn (the least set that holds the three). The library's `reduce_real` gives its
routine to `tree_real`, which calls it and gives it to itself and to `long_tree_real`, which hands
it to the units of a `DPAR` and gives it to `serial_tree_real`, which calls it in a loop: a
reduction with a simple routine that is known at the call is a chain of four copies.

*What stands in place in such a copy.* At a call in a loop the routine the copy was made for stands
in place as any routine within the inline budget does where a loop names it, light or not; what it
needs cleared is then cleared at every call of the copy, also when the loop runs no turn or the call
stands in a branch that is not taken (a routine of six `whole` calls given to a routine whose loop
runs no turn: 7.3 ns a call for 3.7, 9.0 until X95 cleared the same words by fewer stores; the same from one turn on). At a call outside a loop only where it is light: simple, no slot of
its own, one yield at its end, and every value of a plain mode (an integer, a real, a truth value, a
character, bits; so it calls no routine, for a routine is no plain value). The text of a light routine adds to a frame only words that are written
before they are read; a slot, or a value that may hold a pointer, is cleared at every call of the
routine that holds it, at every place the text stands in, reached or not. The library's tree of at
most sixteen elements has seven calls of its routine and elaborates none of them for a row of one
element: with the larger of two reals in place there (a slot a place) the prologue of the copy
became a string store under the emitter of that day and a reduction of one element took 17 ns for 9,
with a routine that has a row of its own 30 (since X95 a slot costs half a store where it stands and
no string store: the roadmap asks for the rule to be measured again). So `x + y` and `x * k + y` stand in place in the tree and in the loop, the larger of
two stands in place in the loop and is called in the tree, and for a routine with a row or a
variable of its own no such copy is made. A copy made for a parameter that the routine hands to a
body itself has every routine it was made for in place by the rules of every call, also one at a
second parameter that is only called (X84 made that copy for the first routine alone). In a copy the
parameters of a simple routine put in place are the values of the arguments, not slots: the frame of
a copy with light routines in place is that of its routine and eight bytes for every value of theirs
(sixteen for a `LONG` value). None of those bytes is cleared (X95, `doc/native.md`: a prologue clears
the cells in which a value lies that may hold a pointer, and a light routine has none), so the
prologue of such a copy clears what its routine's clears. A routine with a local generator keeps its slots: the environ that is written
around its text where it stands in place names them from the first on.

Two things follow that are no copies. A module on the stack calls its continuation through a routine
parameter (`spec/modules.md` section 10): where the module's routine is put in place, the
continuation is known and stands in place too. And a C routine (`NEST C`, also `PURE` and
`BLOCKING`) given to a short routine is called where the short routine stood. `check-opt` runs every
module test with the optimiser on the three engines.

*The copies have a budget.* One copy for a routine and what it is given bounds nothing: a routine
with eight routine parameters that calls itself with the list shifted asks for a copy for every
word over the routines it meets (19 680 copies and 11 GB for a program of ten lines), and a routine
of 300 statements given 40 routines would be written 40 times. A copy weighs the instructions of
its routine and of the bodies that one makes and of theirs, and the copies of one routine may add no
more than the growth bound of the copies in place (`inline-growth`, 1000 in a processor record:
`map_real` weighs 34, so 29 routines can each have their copy of it in one compilation; a routine
that weighs more than the bound has none), and a routine that weighs no more than the bound may
have four copies whatever they add (X90: the loop of the library's reductions weighs 481, which the
bound alone gave two routines a compilation; what the copies of one routine add is then at most
four times the bound). The lowered routines are rebuilt in their order and the
copies in the order they were asked for, so which calls get a copy when the bound is reached is
decided by the text and is the same at every compilation; a call that gets none is the call it was,
of the routine as it stands, and the account says so. What a copy then gains in place inside
(the routines given) is judged as in any routine. The copy for a routine and what it is given is
found through a table of chains.

*The sites judged as before.* A call in a body of a routine named outside is a site of that routine
now, and the copies of a routine in place may add no more than the growth bound in all. The sites
that were known before a body's parameter could be (outside the bodies, and those of the standard
environment inside them) are judged by their own number, as they were; the sites known through a
body by the number of all. So whatever was copied in place without this rule is copied in place
with it, and the bound holds as before. (The body of a `DPAR FOR` is a loop, where every site is
copied whatever their number; the bound decides in the units of a `DPAR`.)

`tests/opt/known.a68` and `tests/opt/copied.a68` are the decisions, `tests/opt/budget.a68` and
`tests/opt/sites.a68` those of the budget and of the sites (under a smaller bound, by their
flags, to keep the texts short), `tests/opt/placed.a68` those of X90; `tests/tools/given-check.py`
counts the copies of the library's reductions and the calls of a routine value left in them (their
dump is no golden: the library's text moves), and `tests/tools/treecost-check.py` reads the
prologues of the copies of the library's tree in the native text; `tests/tools/inbody-check.py` counts the calls of routine values
left in the bodies of the native text; `tests/tools/copycost-check.py` bounds the copies and the
instructions of generated programs that ask for copies without end or of long routines; `make
check-opt` runs the library's tests with the optimiser as well (the bodies of its modules call
routines of the modules, and its kernels and maps are copied for the routines the tests give them).
One thing can be told: a routine handed to such a routine *before its declaration has been
elaborated* (undefined by the Report; a call of a routine value that is not there yet is
`F-undefined-value`) runs under the optimiser where a copy is made, as an early call of a declared
routine does on the native engine (`doc/validation.md`, `check-self`).

## The table of sites: `VECSITES`

`src/ir/vecsites.a68` (X177a) works out, on the IR the emitters are given (after the optimiser where `--opt` is given),
what a program does with the storage of each vector generator: the consumers that take the row lent, its host reads and
writes before and after them, and where it escapes. The emitters write it into the table of sites (format 2,
`doc/native.md`, "Vector generators and the table of sites"); `pa68ir --vec-sites` prints it in the place of the dump.
It changes no instruction: the table is a hint for the scheduler of shared memory.

## Which bodies a device can run: `DEVSUBSET`

`src/ir/devsubset.a68` (V7a) decides, on the IR the host's emitter gets (after the optimiser where `--opt` is given),
which bodies of `DPAR FOR` loops a device can run to the host's bits. It changes no instruction: the verdicts are
written into the table of sites, and since V7b the native emitter writes an entry for every eligible body of a program
compiled with `--vec`, which the layer of devices runs where a device takes it (`doc/vec.md`). A body is eligible
where every instruction of its routine is of the subset below, every value it makes and
every slot it reads holds a value of a mode a device holds, and the loops that make it capture the same modes. The rule
names what is fine: an instruction kind, a hole, a mode or a use of a value it does not name makes the body ineligible,
also one that a later change adds to the IR.

- Control: `nop`, `label`, the branches, `ret`, `void`, `relax`, `assert`, `fail`, `enter`, `leave`, the steps and
  tests of loops, `task-index`.
- Values: `const` and `skip`; `widen` of an integer or a real to a real; the holes of integer, real, truth-value,
  character and bits arithmetic, comparisons and conversions that a device does to the host's bits (with `OVER`, `MOD`,
  `/` of integers, `ENTIER`, `ROUND`, `LENG`, `SHORTEN`, `REPR`), `sqrt` and the constants of the environment. Not:
  `**`, the shifts and the other operations of bits on single bits, `BIN`, the functions of `exp` to `arctan`,
  `random`, strings, transput, complex numbers.
- Storage: loads and stores of the body's own frame; a load of a slot of a frame further out only where the whole IR
  stores that slot once, with a constant of the environment (`max int`, `pi`, `small real` are identities of the
  standard prelude, and every other free identifier of a body is captured); a captured row read by subscripts (no trim)
  and asked for its bounds; the store of an iteration's value into the result's elements.
- Variables: a `loc` of a plain value whose name is only dereferenced, assigned to, changed by an assigning operator,
  voided, or kept in a slot of the body's frame that holds nothing else (without the optimiser every variable is such a
  name in a slot).
- What the body reads of its own storage, a slot of its frame or a variable, is written before on every path from the
  routine's entry: a forward analysis over the routine's blocks, in which a block's paths in, a loop's head among them,
  count as written only what all of them wrote, and in which no path is told apart by its condition; a name that may be
  one of several variables (`(c | x | y) +:= 1`) counts as unwritten where it is read. Otherwise the host would read
  what the frame or the variable held before, with the optimiser what the iteration before it in the same chunk left,
  and a device something else. A body refused so costs its loop the device, never a bit.

The modes a device holds are integers of 64, 32, 16 and 8 bits, bits of those widths, truth values, characters, `REAL`
(binary64) and `SHORT REAL` (binary32), and rows of these as captured values. A captured value of another mode is
allowed where the body never loads it: the optimiser puts the routine a body was given in place and leaves the
capture, so `--opt` lets more bodies run on a device (`tests/vec/bodies.a68` has three that are eligible with it
alone). Beside the verdict stand the first reason a body is not eligible and the instruction where it stands, the
formats it needs, the checks of its unit, its captures as the record of a chunk holds them (offset, bytes, kind,
width, dimensions: the native emitter's `args_record`), the result's kind and bytes, and its *profile*: one pass
through the routine, the bytes it reads from captured rows and writes as its result, its operations by class
(binary64, binary32, integer, conversions, comparisons and branches) and whether it has a loop of its own. The
profile is a mix, not a cost: the layer is to scale it by the host's measured cost of an iteration.

`pa68ir --vec-bodies` prints the verdicts in the place of the dump (`--check=LIST` and the program's pragmats give the
checks they take); `tests/vec/bodies.a68` holds a body for every row a legal program reaches, in and out, with its
expectation on the line where it begins, and `tests/tools/devtext-check.py` (in `check-vec`) holds the verdicts to
those and to a predicate of its own over the dump, without the optimiser and with it, and that predicate alone over
every body of the tests with `DPAR FOR` loops or access clauses (the library's bodies among them). A wrong verdict
shows in no value. The emitters write a body's verdict into the table of sites (format 3, `doc/native.md`).

(V7c) The OpenCL C text of an eligible body is written by `OPENCLC` (`src/backend/openclc.a68`) from the same IR the
verdict was made of, for the native emitter's entries and for `pa68ir --vec-texts`: one handler an instruction of the
subset, the holes of `device_holes` in the C emitter's forms with the flag where the host's helper may fail. A form it
does not write (none of the tests' bodies has one) leaves the body without a text, and no device that takes OpenCL C
runs it.

## The optimiser's account: `--explain-opt`

`pa68c --explain-opt` runs the optimiser as `--opt` does and writes its account to standard error, one line per note
with the source position of the node it names: a call inlined (callee, caller, depth), a local generator replaced by its
value, a routine copied for the routines a call gives it with what the copy weighs, a call that got no copy because
the copies of its routine had reached their bound (X84), and per routine the loads forwarded or promoted, the
stores and pure values deleted, the branches split and the environ brackets elided. The notes come from the passes in the order they ran (`OPT`'s `optimise_explained`); the last
line counts them. The account is the observability item of Milestone E (`plan/x5b_design.md`).

## The listing: `pa68c --ir-listing=FILE`, `pa68ir --source`

The listing (X175, decision D109) is the IR a compilation compiles with its source between: `pa68c --ir-listing=FILE`
writes it beside the text of `-o` (the wrappers hand the switch on), after the optimiser where `--opt` is given, as
the lowering made it otherwise; `pa68ir [--opt] --source FILE` prints the same on the standard output. It is made by
`LISTING` (`src/ir/listing.a68`) in one pass behind the code, and nothing of a compilation changes with the switch (the
texts are the same byte for byte); without it nothing is made or written.

- It is the dump of `pa68ir`, line for line: the routines the dump shows (the last unit's, and the optimiser's copies
  that a shown routine makes or runs; with `--all` every routine), each under the dump's head line, their instructions
  in their order and in the dump's text, modes written out in full. Between them stand three kinds of line: a line of
  the source, a comment (a line that begins with `#`) and an empty line.
- A line of the source is `FILE:LINE | TEXT`, the line numbers of a file padded to one width. It stands before the
  instructions made from it: the place of an instruction is that of its node's token in the unit `unit_of_token`
  finds for it, the rule of the native emitter's line table. Before an instruction whose place (file, line, and the
  routine whose text it is) differs from that of the last line shown, the listing shows the code lines behind the
  furthest line of that file and text shown in this routine up to the instruction's line, or the line alone where it
  is not behind that one (a loop's head tested again, a jump back, the lines of a routine put in place). The head of a
  routine counts as shown up to the line before it, so the lines from a routine's head to its first instruction are
  shown. Instructions without a place stand under the line before them. A Markdown document's prose lines are no code
  lines and are not shown.
- `again` marks a line shown before anywhere in the listing. `from routine N` marks a line of the text of routine N
  that the optimiser put into the routine listed: a routine put in place of its call (X90), a routine given to a
  copy (X84), a routine of the standard prelude or of a module; a copy's own lines (those of the routine it copies)
  are not marked. Whose text a line is the lowered IR says: the routine that alone has instructions made from the
  node before the optimiser (a node lowered in several routines, the bounds of a mode declaration, gets no mark).
- At the end, a comment line for each routine of the units given before the last one that the compilation needs (X78)
  and the dump does not show: its number, kind, name, place and number of instructions (`pa68ir --source --all` lists
  them whole). A routine that another object holds (a module compiled separately, the standard environment of a
  packet compiled for linking) has its line too.
- What it costs: the dump's cost for the routines it shows (a dumped instruction spells its modes), the texts of the
  units read again and an index of their lines. On the compiler at stage 0, `pa68c --native --ir-listing` (the
  driver's routines and a line for each of the compiler's routines it needs) takes 1.8 % more page faults and storage than the plain compilation (2.51 against 2.47 million, 10.0 against 9.9 GB) and some 2 % more time (4.73 against 4.61 s), 1.6 % with the optimiser; the listing has 4 634 lines; `pa68ir --all
  --source` against `pa68ir --all` (every routine of the compiler) takes 1.7 % more page faults (5.82 against 5.73 million; 23.3 against 22.9 GB) and 3 % more time (6.96 against 6.75 s), for a listing of 494 909 lines against the dump's 391 880. A dumped line costs the
  bootstrap stage 50 KB (its modes spelt), so a listing of the whole compiler is the dump's price; the source lines
  add little. `tests/tools/listcost-check.py` bounds the compilation natively, with and without the optimiser, and the
  listing of one module (`src/ir/opt.a68`, 3.6 % over its dump): its page faults and resident set by the least over
  three rounds, its time by the median of each round's ratio of the two runs (X182).

`tests/ir/listing` holds goldens of the listing, as the lowering made the IR (`.lst`) and after the optimiser
(`.opt.lst`): a loop with comments and blank lines, a routine put in place, one put in place on the line of its own
text, a routine copied for the routine it is given, a jump back, a program with a module given with `--prelude`, a mode of a module whose bound is lowered in the
program, a Markdown document. `tests/tools/listing-check.py`
reads the rule a second time, with the places of the instructions from the native emitter's comments, over the run
tests and two sources of the compiler, with and without the optimiser, after twelve defects planted into right
listings. An example, the start of `tests/ir/listing/inline.a68`'s listing after the optimiser (the numbers are those
of one build, the mode of the `unite` cut):

```
# the IR of tests/ir/listing/inline.a68 after the optimiser, each source line before the instructions made from it (doc/ir.md, The listing)
# a source line is FILE:LINE | TEXT; again: the line was shown before; from routine N: the text of routine N, which the optimiser put here

routine 1940 program at 4:1: 0 parameters, 8 slots, parent 1
tests/ir/listing/inline.a68:4  | BEGIN
tests/ir/listing/inline.a68:5  |   PROC square = (INT v) INT:
  34781: enter
tests/ir/listing/inline.a68:6  |     v * v;
tests/ir/listing/inline.a68:7  |   INT sum := 0;
  34782: const INT 0
  34783: st [0:6] %34782
tests/ir/listing/inline.a68:8  |   FOR k TO 4 DO
  34784: const INT 4
  34785: const INT 1
  34786: st [0:3] %34785
  34787: const INT 1
  34788: label L1814
  34789: ld INT [0:3]
  34790: loop-test BOOL %34789 %34787 %34784
  34791: brfalse %34790 L1815
tests/ir/listing/inline.a68:9  |     sum +:= square (k)
  34792: ld INT [0:3]
tests/ir/listing/inline.a68:6  again from routine 1941 |     v * v;
  34793: hole INT int times (%34792 %34792)
tests/ir/listing/inline.a68:9  again |     sum +:= square (k)
  34794: ld INT [0:6]
  34795: hole INT int plus (%34794 %34793)
  34796: st [0:6] %34795
tests/ir/listing/inline.a68:8  again |   FOR k TO 4 DO
  34797: loop-more BOOL %34792 %34787 %34784
  34798: brfalse %34797 L1815
  34799: loop-step INT %34792 %34787
  34800: st [0:3] %34799
  34801: br L1814
  34802: label L1815
tests/ir/listing/inline.a68:10 |   OD;
tests/ir/listing/inline.a68:11 |   print ((whole (sum, 0), new_line))
  34803: ld INT [0:6]
  34804: unite UNION (SHORT SHORT SHORT INT, ...) %34803
```
