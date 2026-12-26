# Debugging a native program

`-g` makes `pa68nc` describe the program to a debugger: its routines, their parameters and variables, and the modes. This
document says what `gdb` shows then, and how the description is made.

## Where to look

| Subject | Section |
|---|---|
| making a program that can be debugged | [Asking for it](#asking-for-it) |
| lines, routines, calls | [Stopping](#stopping) |
| how a value of a mode is written | [What a value looks like](#what-a-value-looks-like) |
| `<optimized out>` and its like | [Where there is no value](#where-there-is-no-value) |
| what has no description | [What is not described](#what-is-not-described) |
| the emitter's side | [How the description is made](#how-the-description-is-made) |

## Asking for it

```sh fragment
pa68nc -g prog.a68 -o prog
gdb ./prog
```

`pa68nrun` and `pa68c --native` take the switch too. A module that is compiled by itself is described where its own
compilation has it.

The program runs as it does without the switch. Its code and its data are the same, byte for byte, and only sections
that are not loaded are added.

Through C, `pa68cc -g` puts the lines of the source into the C text. `gdb` then stops at source lines, and shows the
variables of the C text.

## Stopping

`break prog.a68:12` stops at a line, `break work` where the routine `work` has taken its parameters, and `start` where
the program begins.

An operator has the name that the source gives it. A routine text without a name is `routine text`, and a body is
`DPAR FOR body`, `ASYNC clause` and so on.

`backtrace` writes the parameters of every routine, and `up` goes to the routine that called. Below `program` stand the
routines of the runtime.

### Calls

A routine of the program cannot be called from the debugger: it takes the frame around it as a hidden parameter. `gdb`
says that it does not follow the calling convention.

For the same reason `finish` goes back to the caller without the value that was yielded. The variable that receives it
shows it.

## What a value looks like

### Plain modes

| Mode | Shown as |
|---|---|
| `INT`, `BITS`, `REAL` of any size | a number; `print/x` for the digits of `BITS` |
| `BOOL` | `true`, `false` |
| `CHAR` | its code and the character: `97 U'a'` |
| `REF M` | an address; `print *name` for what it refers to |

A variable is shown by its value. An identity is a constant of its mode.

Behind the address of a name of a `CHAR`, `gdb` writes the characters that lie there, the one that is meant and those
after it.

`whatis` and `ptype` write modes as diagnostics do: `[] REAL`, `REF INT`.

### Rows and strings

A row is an array with the bounds it has: `print a`, `print a[3]`, `print a[2][1]` for two dimensions.

A string is text: `U"abc"`. Null characters at its end are not written. A row without elements is `<not allocated>`.

A `BYTES` value is a text of its length.

Elements that do not lie side by side have no value to show, as `gdb` cannot read them: a column of a matrix, or a field
of a row of structures. A variable that holds their copy is shown.

An element beyond the bounds is not refused by `gdb`, which reads whatever lies there.

### Rows inside rows

The elements of a row that hold rows themselves are shown as descriptors: the address of the elements, the offset, the
bounds and the stride. `gdb` can take the bounds of such rows from the first element only.

### Structures

A structure is written with its fields, and `print name.field` selects one. A linked list is followed by `->`.

### Unions

A union says which constituent it holds, and what it is: `{holds = <INT>, value = 42}`. `print u.value` takes the value
alone. A union that has got no value holds `<undefined>`, and one that holds `EMPTY` has no value.

A union in the elements of a row names its constituent only. `gdb` would take the mode of the first element for all.

### Routines and futures

A routine is the address of its code, with the name it was declared by, and the address of its environ.

`print *f` tells the state of a future: `<pending>`, `<running>`, `<yielded>` or `<failed>`. When it has yielded,
`print *f->value` is what it yields.

## Where there is no value

The debugger shows the right value of a variable or says that there is none. It says so in one of these ways:

| What `gdb` writes | |
|---|---|
| `<optimized out>` | the usual form |
| `Location address is not set.` | the same, of a row, a union, a structure with one of them, a name of one, and of what a routine around has not declared yet |
| `Cannot access memory at address 0xa68...` | the elements of the row do not lie side by side |
| `<incomplete type>` | the mode has no description |

A variable has no value before its declaration is elaborated, behind its range, and where a jump may have passed over
its declaration.

### Between two instructions

This holds at every machine instruction for a value of one word. A longer one, a `LONG INT` or a structure, is stored by
several instructions: `stepi` and a watchpoint may see its new part beside the old one.

### Names

What a routine applies of the routines around it and of modules is shown while it runs.

What it sees and does not apply is known by its name and has no value there. `up` goes to the routine that declares it,
where that one has called.

A name stands for the declaration that the text sees at the place of the stop. What a module reveals is shown in the
clause behind `ACCESS`, and hides there what is declared around.

The body of a parallel or concurrent clause has values of its own of what it applies, and they are shown.

### Spellings and labels

A name is known in every spelling that the source has, and without its underscores. Its value is shown for the spelling
of its declaration. The identifier of a label has no value.

A name of a module that is compiled by itself has its value under the first spelling that the program has.

### With the optimiser

`--opt` keeps many values in no fixed place, and puts short routines into the text of their callers. Most variables have
no value then. For looking at variables, compile without it.

A stop in a routine that stands in the text of its caller is a stop there: its own variables have no value, and no
variable of the caller is shown for one of them.

### Watching a value

`watch count` stops where the value has changed. A watched row, union or structure is told as gone at the end of its
range, and the watchpoint is deleted.

A watched string or flexible row is the elements it has when the command is given. An assignation gives the name others,
which `gdb` does not see: watch a structure that holds it, or stop at the assignations.

## What is not described

- Values of `FORMAT`, `FILE` and `CHANNEL` modes: the mode is named, and the value is an incomplete type.
- The entries through which a task begins a body.
- A mode whose values are too large to be laid out: it is named, without a size and fields.

Where a loop takes several turns at once, a stop inside it sees the turns that are taken singly.

## How the description is made

`src/backend/dwarf.a68` makes it, in DWARF 5. The language code is `DW_LANG_Algol68`.

### From the lowering to the emitter

The lowering notes a row for every declaration that has a slot: the routine, the slot, the node, the mode, and the
environ it belongs to. It does so only under `-g`.

The nodes tell the rest. An instruction carries the node it was made for, and the node's environ says in which range the
instruction lies. The optimiser keeps the nodes, so nothing else is handed through it.

### Where a value is

`plan_debug` follows the stores of a slot over the control flow of its routine. A value is there where every way to the
instruction has stored it since the range began.

A label to which another routine jumps is reached from every call behind the making of that routine, or of the one in
which it is made.

The emitter writes the places as lists: the slot in the frame, or the register where the slot has a home. The base of a
frame is `%r12`.

A real in a register is stored to its slot around every call, and there the slot is its place. A call that never returns,
which is that of a failure, leaves it nowhere.

### What lies in other frames

A routine reaches what it applies through the static links, and so does the place that a debugger is given.

Such a value is shown if the routine was made behind its declaration, or in a routine that was. What a module declares is
there for everybody who sees it, since its prelude has been elaborated.

A variable is asked otherwise if its declaration calls no routine before it has its value and no jump leaves it: its place
looks whether the slot is still empty.

The variables of a module that is compiled by itself lie at the symbols that its object defines. The layout of its frame is
not known to the program.

### What a name stands for

The identification tells which declarations an access clause reveals, and the lowering hands that on with the
declarations of every range.

A description of something declared outside a routine stands in the range where the text sees it under its name, and has
its value at the instructions of such text. So two modules that reveal one name are kept apart.

An instruction that belongs to a text outside the routine sees none of its names. Such are the bounds of a mode that is
declared outside, and code that the optimiser has put in place.

### Names without a place

A debugger that does not find a name in a routine goes on to the whole program, the C library included. So every
identifier of the object stands once more in its unit, in each spelling, without a place.

Where an identifier has several modes, none is named there.

In code of another routine that the optimiser has put in place, no variable of the routine around it has a place.

Only a routine declared inside that one sees its variables. Its code is a range with its own names, which hide them.

Every copy of such code is a range of its own, so that a breakpoint at a line stops at each of them.

### Rows for a debugger

A row is an array type whose data and bounds are read from the descriptor. The upper bound of a flat dimension is given as
the lower one less 1.

Where a stride is not the size of what it steps over, the data are said to lie at an address that no program has. `gdb`
takes strings as they lie in storage, and does not survive every strided array.

`tests/tools/debug-check.py` asks `gdb` for the values of programs whose comments say what is due, and of generated
programs that print their own variables.
