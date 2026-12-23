# Modules in the IR

For whoever changes how modules are lowered. What modules mean is in `spec/modules.md`, and how a program uses them in
[Modules](../modules.md).

## The two forms

| Form | Where its storage lies | When |
|---|---|---|
| laid out for the run | a static frame | the module is elaborated at most once |
| on the stack | the frame of an ordinary routine | in every other case |

### Which modules are on the stack

- one that a clause invokes where it may be elaborated more than once: in a routine, in a loop, behind a label, in the
  text of a module, or a second time;
- one that is invoked together with such a module;
- one that a clause inside such an invocation invokes;
- every module that is declared in a range.

### Who decides

`stack_modules` among the facts of `module_facts` (`src/syntax/compilation.a68`), which a pass asks for once. The
engines know nothing of the forms.

### Which module a call names

A module has one index, and `named_modules` says which one a call names: that of the nearest range around the call that
declares the indication, else a packet's.

- What an access clause reveals is a range too, with the modules that the called ones publicize. The clause's own calls
  are resolved outside it.
- A mode, an operator or a priority of the same bold word in a range between hides the module (`E-MOD-19`).

`module_named` applies the same rule to the tokens, before there is a tree. Change the two together.

## A module on the stack

### Its routine

It is `M (imports..., continuation)`, a child of the last static unit before it. A module declared in a range is a child
of the routine its declaration stands in.

1. It elaborates its prelude.
2. It calls the continuation with the declarations that are applied outside its text.
3. When the continuation returns, it elaborates its postlude.

All of this lies in the environ of the prelude.

### The clause that invokes

`ACCESS U1, ..., Uk` is a chain of continuation routines, each a child of the one before. The i-th has the declarations
of `Ui` as its parameters and calls the next module.

The last one is the enclosed clause. It stores the yield into a slot of the routine around, where it is checked against
the environ around.

### Imports

They are the declarations of other modules on the stack that a module's text applies. Its caller hands them on.

An access clause applies the imports of the modules it invokes where it stands. So

- a module whose text invokes takes them itself;
- a routine text with such a clause needs the environ they are in.

The scope analysis makes the lists (`find_imports`), and the lowering reads them.

### Modules that a module publicizes

A module declared with `PUB` has a slot in the routine of the module around it. The slot holds its routine, made over
that invocation, and is handed on like everything publicized.

A clause outside calls the value it was handed.

### Examples

`tests/ir/stackmod.a68`, `tests/ir/localmod.a68` and `tests/ir/pubmod.a68` show the routines.

## Postludes that are pending

### The list

While the continuation runs, the postlude is pending: a `GOTO fin` elaborates it. The prelude keeps the list
(`rt/prelude/modules.a68`). Every entry has a number that grows, and the *strand* that noted it.

### Strands

The program is one strand, and every constituent of a parallel clause is another, under the one that elaborates the
clause. They take turns, so the list has to know whose an entry is.

### Where the lowering says which strand runs

- at the beginning and at the end of a constituent;
- behind the parallel clause;
- behind a `DOWN`;
- at a label in a routine: what the strand of the label's clause, or one under it, has noted since the clause was
  entered is left behind by the jump.

In the program's own routine, the text tells how many postludes are pending at a label.

All this is written only where a module on the stack has a postlude.

## The scope of what a module declares

### The rule

Both forms have the scope of their invocation (Companion M, 3.4 (5)).

- The outermost range of a module laid out for the run is the environ of its frame. It gets a fresh age where the module
  is invoked, and has no bracket.
- The clause that invokes is an environ without a bracket too. Its age is that of the module it invoked last. A yield
  that is judged directly in its enclosed clause takes this age, where that clause declares nothing.

### One clause, one scope

The modules that one clause invokes for the run have one scope, those of their heads included. Each one after the first
takes the age of the first (`age_from`).

So a text over the accessing module may be kept by the other one. `tests/mod/static_head_own.a68` and
`tests/mod/static_one_scope.a68` are the cases.

### Routine texts in the clause

A text over nothing but what the clause's modules declare has the scope of the newest invocation it applies. This
matters only where the text can outlive the clause.

### When a text can outlive the clause

`outlives` in the lowering decides. For a pure text the rule is that of
[the frozen environment](captures.md#which-texts-are-concerned). Another text cannot, where it is

- called where it stands;
- handed as it is to a known routine that only calls it;
- kept by a variable of the clause that is only called;
- declared and only called.

A text inside a deterministic body of the clause is the body's.

### How such a text is made

- Among modules laid out for the run nothing is needed: they have one age.
- On the stack, the text becomes a child of a capture routine, whose slots are what it applies of the modules. So it may
  outlive the clause, and the module's postlude may call it (`tests/mod/text_scope.a68`).
- There the age of the invocation is a parameter of the continuation, behind the bounds, only where such a text needs it
  (`needs_age`).

### What a head's module declares

In the text of a module laid out for the run, it belongs to the environ of the head's module. That module may keep a
text over it alone (`tests/mod/static_head.a68`).

### How its age is found

The `closure` of such a text or format names the age of that module's frame, which `env` 2 finds further up the static
chain (`tests/mod/scope_between.a68`). A text that applies its own module's declarations too is as old as its own.

A text over what several other modules declare, and nothing of its own, is as old as the newest of them
(`tests/mod/scope_two_others.a68`). The scope pass names them (`several`); the text takes the greatest of their ages
where it is made.

### In a module on the stack

What a module laid out for the run declares is found in the same way (`tests/mod/scope_range_module.a68`).

What another module on the stack declares is a parameter of every module on the stack in whose text it is applied.

So it is of a module of a range, also where only the head of the module around accesses the other one.

A text over it has the scope of the innermost module in whose text it stands. This is the stricter case that
`spec/modules.md`, section 10, names.

### Bounds of a module's modes

A bound that is a routine of its own is handed to the continuation behind the declarations, as a `PROC INT`, where a
declarer outside applies the mode.

## How this is checked

`make check-modgen` and `make check-modlife` compare generated programs with a model of the module rules, on every
engine. The tests of `tests/mod` run in `make check-lib`.
