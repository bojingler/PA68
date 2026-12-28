# `pa68i`: the interactive engine

`pa68i` reads inputs, runs each one, and keeps what they declare for the inputs behind them.

```text
$ pa68i
> INT x := 3
> x + 4
                  +7
> PROC f = (INT n) INT: n * x
> f (5)
                 +15
```

The end of the input (Ctrl-D) ends the session.

## Two engines

| Command | What it does |
|---|---|
| `pa68i` | interprets the inputs |
| `pa68i --native` | compiles every input and loads it into the running process |

A session gives the same results on both. The second one runs the C compiler `cc` for each input, which assembles and
links it, and does not work without one. Long computations then run as compiled code.

## A program as one input

`pa68i FILE` runs a program once. There are no prompts and no values are shown, and the program's status is that of the
command. `pa68jrun FILE` is the same with `--native`.

## Writing inputs

### What an input is

An input is declarations and units, with semicolons between them:

```sh run
"$PA68"/pa68i --prompt= --more= <<'END' | grep .
INT a := 1; a +:= 1; INT b = 2
a + b
END
```
```output
                  +4
```

A `POSTLUDE` in an input is refused (`E-MOD-22`).

It is read in upper stropping, whatever the switches say about dialects. They are for a program given as a FILE.

### Several lines

An input goes on while a bracket, a comment, a pragmat or a format text is open. The prompt is then `. `:

```text
> BEGIN
.   INT q = 3;
.   q * x
. END
                  +9
```

- Blank lines and comments alone are passed over.
- An input that the end of the session leaves unfinished is told in one line and not run.
- A last line needs no newline behind it.

### `PUB` in an input

Nothing of an input is publicized, and `PUB INT k = 1` is `E-MOD-7` as in a program: later inputs see `k` without the
word. It stands in the prelude of a module.

### Reading in an input

What `read` in an input reads stands in the lines behind that input:

```text
> INT k; read (k)
42
> k
                 +42
```

### Prompts

`--prompt=TEXT` and `--more=TEXT` set the two prompts. Without text there are none:

```sh run
"$PA68"/pa68i --prompt= --more= <<'END' | grep .
[] INT squares = (1, 4, 9)
whole (squares[2] + squares[3], 0)
END
```
```output
13
```

## What is shown

A value is shown only where the input is a single unit.

| The input is | What appears |
|---|---|
| a unit with a value that `print` can show | the value |
| a unit with another value | its mode, for example `: PROC (INT) INT` |
| several units or declarations | nothing |
| an assignation, also in brackets | nothing |
| an access clause or a closed clause | what its last unit yields, by these rules |

An input that begins with an operator or a mode of an earlier input is shown like any other.

## What stays

### Names

What an accepted input declares is seen by all inputs behind it. A later declaration of the same name hides the earlier
one.

An operator that an input declares hides an earlier one whose operands can be the same.

Such a declaration lives as long as the session. So a heap name takes a routine over an earlier input, which in a
program is `F-scope` (`spec/manifest.md`, "The scope of a heap name"):

```sh run
"$PA68"/pa68i --prompt= <<'END' | grep .
INT base := 40
HEAP PROC (INT) INT p := (INT k) INT: base + k
whole (p (2), 0)
END
```
```output
42
```

### The checks

`PR check LIST PR` holds from its input on. An operation takes the checks in force where its text stands. So a routine
keeps the checks of the input that declared it:

```sh run
"$PA68"/pa68i --prompt= --check=overflow <<'END' 2>&1 | grep -o 'F-[a-z-]*'
PROC short = (LONG INT n) INT: SHORTEN n
PR check no-overflow PR
short (LENG max_int + LONG 1)
END
```
```output
F-integral-overflow
```

`doc/options.md` lists the checks. The interpreting session always checks the bounds of rows.

`PR check no-bounds PR` reaches `ELEM` of bits and `bits pack`. It does not reach `ELEM` of bytes and `bytes pack`, which
are routines of the standard prelude: they have the checks of the command line.

### Files

The files an input opens stay open for the inputs behind it. A line that an input has begun in one goes on in the next.

The standard output stands at the end of its line when an input begins, as the terminal does. `char_number (stand_out)`
says so. An input that has stepped back puts nothing over what an earlier one has shown.

## Inputs that fail

### Refused before they run

The diagnostics name the input by its number, `input 3:1:5`, with the line and the column in it. The input is dropped,
and the session goes on.

### Failing while they run

Such an input is dropped too, and the next one takes its number. What it did before it failed remains.

- Nothing sees what it declares.
- The checks it switched end with it.
- What it stored into an earlier variable keeps working, also a routine of its own.
- An assignation of a structure or a row that is refused at one field or element has assigned those before it, and none
  behind it.

A stack that ends is such a failure. With `--native` the session itself ends where that happens deep inside the runtime
or a C function.

### `GOTO stop` and `GOTO fin`

They end their input alone, and it is dropped like one that fails. They are no failure, and nothing is said.

### `posix_exit`

`posix_exit (n)`, with `--gnu`, ends the whole session with status n (modulo 256), as it ends a program. No postlude is
elaborated.

## Modules

### Modules an input accesses

A module that an input accesses is found as in a program (`doc/modules.md`) and is elaborated then. It stays for the
session, with the text it had then, also when its file changes.

### When its elaboration does not complete

That is a failure, a `stop` or a `fin` in it. The next input that accesses the module finds its file again and
elaborates it again.

A module that was elaborated stays, whatever becomes of the input that brought it.

### Units given at the start

The units of `--prelude` and of `--standard` are elaborated before the first prompt. Where one does not compile, or does
not run to its end (a failure, a `stop` or a `fin`), the session does not begin (status 2).

That is told once, and also where no input follows. What such a unit reads comes from the session's standard input,
before the first input.

The inputs begin with the checks that these units leave. So a `PR check` in one of them holds for the inputs too.

### The end of the session

The modules are revoked, the newest first, and their postludes are elaborated.

- A `GOTO fin` in a postlude goes on with the postludes left. A `GOTO stop` ends them.
- A postlude that fails is told, and those behind it are left out. The status stays 0.

## C libraries and callbacks

### Libraries

An input names a library with `PR link "name" PR`. It is loaded before anything of the input runs, from the directories
of `-L` and then the system's. Later inputs need no pragmat for it.

- A library that is not found makes the input fail before it runs.
- One that a module given at the start names is loaded before the first prompt. Where it is missing, the session does
  not begin.

A session takes no `-lNAME`. `doc/foreign.md` says how the C symbols are found.

### Callbacks

A routine given to a parameter of a C function is a callback for that call alone.

A *durable* callback (`NEST PA68 "callback"`, `spec/foreign_interface.md` 4.4) outlives the input that made it. During a
later call of a C function, C may call it

- inside that call;
- from a thread of its own;
- from the helper thread of a call marked `BLOCKING`.

## Stacks

The stacks of a session are fixed when it starts: by `PA68_MAIN_STACK` and `PA68_TASK_STACK`, and by the stack pragmats
of the modules given at the start.

Such a pragmat in an input, or in a module first found for one, is passed over with `W-stack`.

## Limits

- Every input costs an analysis of the whole session, the standard environment included.
- `--opt` is not applied in sessions.
- Tasks of a failed input that still run on workers finish by themselves.

## The switches

| Switch | What it does |
|---|---|
| `--native` | the compiled engine |
| `--prelude FILE` | a module elaborated before the first prompt |
| `--standard FILE` | a unit of the standard environment, elaborated before the first prompt |
| `--gnu` | the names of GNU Algol 68's prelude too |
| `--check=LIST` | the checks at the start; a module given may switch them |
| `--prompt=TEXT`, `--more=TEXT` | the prompts |

`doc/options.md` has them all.

## How this is checked

`make check-repl` runs the transcripts of `tests/repl` on both engines and compares them line by line. `make check-jit`
runs the test programs through `pa68jrun`. [What each check holds](repl/inside.md#what-each-check-holds) says more.
