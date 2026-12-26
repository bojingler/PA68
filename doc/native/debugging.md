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

Elements that do not lie side by side have no value to show, as `gdb` cannot read them: a column of a matrix, or a field
of a row of structures. A variable that holds their copy is shown.

An element beyond the bounds is not refused by `gdb`, which reads whatever lies there.

### Rows inside rows

The elements of a row that hold rows themselves are shown as descriptors: the address of the elements, the offset, the
bounds and the stride. `gdb` can take the bounds of such rows from the first element only.

### Structures

A structure is written with its fields, and `print name.field` selects one. A linked list is followed by `->`.

## Where there is no value

The debugger shows the right value of a variable or says that there is none. It says so in one of these ways:

| What `gdb` writes | |
|---|---|
| `<optimized out>` | the usual form |
| `Location address is not set.` | the same, of a row |
| `Cannot access memory at address 0xa68...` | the same, of a structure with a row in it, of a name of a row, of elements that lie apart |
| `<incomplete type>` | the mode has no description |

A variable has no value before its declaration is elaborated, behind its range, and where a jump may have passed over
its declaration.

### Between two instructions

This holds at every machine instruction for a value of one word. A longer one, a `LONG INT` or a structure, is stored by
several instructions: `stepi` and a watchpoint may see its new part beside the old one.

### Names

A variable of a routine around the one that runs, or of a module, is known by its name and has no value there. `up` goes
to its routine where that one has called.

A name is known in every spelling that the source has, and without its underscores. Its value is shown for the spelling
of its declaration. The identifier of a label has no value.

### With the optimiser

`--opt` keeps many values in no fixed place, and puts short routines into the text of their callers. Most variables have
no value then. For looking at variables, compile without it.

## What is not described

- Values of `UNION`, `PROC`, `FUT`, `FORMAT`, `FILE` and `CHANNEL` modes: the mode is named, and the value is an
  incomplete type.
- Reals that a routine keeps in registers.
- What a parallel or concurrent body takes from outside.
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

The emitter writes the places as lists: the slot in the frame, or the register where the slot has an integral home. The
base of a frame is `%r12`.

### Names without a place

A debugger that does not find a name in a routine goes on to the whole program, the C library included. So every
identifier of the object stands once more in its unit, in each spelling, without a place.

Where an identifier has several modes, none is named there.

In code of another routine that the optimiser has put in place, no variable of the routine around it has a place.

Only a routine declared inside that one sees its variables. Its code is a range with its own names, which hide them.

### Rows for a debugger

A row is an array type whose data and bounds are read from the descriptor. The upper bound of a flat dimension is given as
the lower one less 1.

Where a stride is not the size of what it steps over, the data are said to lie at an address that no program has. `gdb`
takes strings as they lie in storage, and does not survive every strided array.

`tests/tools/debug-check.py` asks `gdb` for the values of programs whose comments say what is due, and of generated
programs that print their own variables.
