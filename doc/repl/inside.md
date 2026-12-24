# The interactive engine inside

For whoever changes `pa68i` (`src/driver/pa68i.a68`), the linker of units (`src/syntax/compilation.a68`) or the
runtime's side of it (`rt/c/pa68jit.c`). What a session does for its user is in [the interactive engine](../repl.md).

## How a session is compiled

### An input is a module

The session makes of input k the module `MODULE Session k = DEF input; SKIP FED`.

For every input the whole session is analysed again, the standard environment first. So modes, identification and the
checks of effects are exact. Then the new module alone runs, with the frames of the earlier ones kept.

### Inputs that hold no unit

- An input of pragmats alone is read as if a `SKIP` stood behind them.
- An input of comments alone is passed over, unless the lexer finds an error in it.

### An input stays as the text that ran

An input that is shown stands in its module as `print ((input, newline))`, in every later compilation too. So the
instructions of its routines and the nodes behind it keep their numbers.

Two things rest on that:

- a future it left pending runs on with the code it was made with;
- the compiled engine answers the positions and checks of its code by node.

### Whether a value is shown

The first compilation of an input decides it, with the session's declarations. An input that is one unit with a value is
compiled again with `print` around it.

The first compilation has given the warnings. The second one is silent.

## Dropped inputs

### Dropped units

An input that ends after its own module began stays as a *dropped* unit, a unit kind of the linker, where it stood. Its
routines keep their numbers, their frame and their checks, and nothing sees what it declares.

An input that ends before that, in a module found for it, is thrown away.

### What a dropped input may still be asked for

- A value that it had not elaborated yet is `F-undefined-value` where it is applied.
- A jump to a label of its prelude is `F-scope`, as for an accepted input whose prelude is done.

### Modules found for an input

- One whose elaboration completed is the session's: it is not found again, and the end revokes it. A session holds one
  copy of it.
- One whose elaboration did not complete stays as a dropped unit of its own. It has no postlude.

The last accepted compilation says which modules there are, also when the last input was refused.

### The text of a module

A later compilation takes a module as the session first read it. Its file is not read again.

## The checks of an operation

An operation takes the checks of the unit its node lies in. The standard environment, the modules given and those found
for them are one unit in this sense.

| Engine | How it decides |
|---|---|
| the interpreter | is given the checks of every unit, and looks when an operation fails |
| the compiled engine, checks in place | the emitter asks for the node's unit when it writes the code |
| the compiled engine, routines of the runtime | they ask for the checks of the node that calls them |

A plain bound of a mode is lowered where a later input applies the mode, with the nodes of its declaration. So it keeps
the declaration's checks.

## The compiled engine

### Attempts

The standard environment and the modules given are attempt 0. Every input is an attempt behind it:

1. The whole session is analysed.
2. The native backend writes the new module alone, as position-independent text (`doc/native.md`).
3. The system's `cc` assembles and links it into a shared object, with `-Bsymbolic`.
4. The object is loaded with `dlopen` and entered.

Objects are loaded with `RTLD_GLOBAL`, so later ones find the names of earlier ones. No object is unloaded: a routine
that was stored before a failure keeps its code.

### What the process keeps

The workers, the collector, the open files and the frames of all modules are the process's.

The local storage of modules lies on a data stack of the session's own. A session that is itself a PA/68 program keeps
its own marks apart from it.

### The main stack

Where a size was asked for at the start, every input runs on a main stack of that size. Otherwise it runs on the
session's own. The interpreting engine turns the request into a depth of calls.

### Where the objects lie

In a directory under `$TMPDIR` that goes at the end. `PA68I_KEEP=1` keeps it, for a debugger that reads the line tables.

### Reading lines

The programs and the session share the standard input, and the runtime takes a block ahead from a file or a pipe. So the
session reads its lines through the runtime too (`jit_line`, `pa_x_jit_line`).

A program's `read` then sees what follows its input.

### Waiting for a line

It is a wait of the pool, like a call of a C function marked `BLOCKING`. Futures of earlier inputs run on, and a
collection does not wait for the next line.

### The session's own work

It is out of the pool's count in the same way: from a line read to the load of its object for the session of the
bootstrap stage, and during the assembler and the linker for one that PA/68 built.

Counted, a collection would wait for a whole compilation, with every worker stopped.

### Why there is no `--opt`

The inliner may change the frame of an earlier unit from one attempt to the next, and the frames are kept.

## The interpreting engine

### Values between compilations

A later input's mode declarations come before the other modes in the table of its compilation. So a value that holds the
number of a mode names the run whose table it belongs to:

- a united value that an earlier input left;
- a callback, whose arguments and result are in the modes of the input that made it.

### When the start is elaborated

The units given are elaborated before the first prompt, whether `--prelude` or `--standard` gives them.

Where none is given, the start is the installation's standard environment. Its elaboration shows nothing, so the
interpreting session leaves it to the first input, which saves the time of a start.

## Libraries of C

- The libraries of the start are loaded before the first prompt, those of an input before it runs.
- A library that is named again is the one loaded, with what earlier calls left in it.
- The system's linker decides before anything is loaded whether every symbol is there (`doc/foreign.md`).
- An input that is refused there is thrown away with the modules found for it.

## The end of a session

The end of the standard input revokes the modules as the end of a particular program does (`spec/modules.md`): newest
first, each in the environ of its elaboration.

A `GOTO fin` in a postlude also writes the books left open on the stand back channel.

`posix_exit` ends the process where it is called: in an input, in a module, in a routine that C calls back, in a
postlude. What was written is written out before.

## What each check holds

| Check | What it holds |
|---|---|
| `tests/repl/*.in` with `make check-repl` | one transcript for both engines |
| `make check-jit` | the test programs on the compiled engine, against the outputs of the others |
| `make check-shipped` | the transcripts on the session that PA/68 built |
| `tests/tools/sessionwait-check.py` | that collections do not wait for a line or a compilation |

A transcript gets `NAME.flags` and `NAME.env` for its switches and its environment.
