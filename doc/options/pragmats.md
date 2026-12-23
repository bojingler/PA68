# Pragmats

What the text of a program can ask of the compiler. Pragmats are read after the switches, so they win.

| Pragmat | What it asks for |
|---|---|
| `PR check LIST PR` | [checks](#checks) |
| `PR real exceptions ieee PR`, `PR real exceptions trap PR` | [how real arithmetic fails](#real-arithmetic) |
| `PR link "NAME" PR` | [a foreign library](#foreign-libraries) |
| `PR stop: revoke PR` | [the postludes at `stop`](#stop) |
| `PR main stack SIZE PR`, `PR task stack SIZE PR` | [stacks](#stacks) |

Any other pragmat is passed over with the warning `W-pragmat`, so that a program written for another implementation
still compiles.

## Checks

```algol68 fails F-integral-overflow
PR check overflow PR
BEGIN
  INT most := max_int;
  most +:= 1;
  print ((whole (most, 0), newline))
END
```

Compiled programs do not check that unless they are told to, as here.

LIST is that of [`--check`](../options.md#the-checks). It may have blanks, and an unknown name is `E-SYN-52`.

### Where it holds

For the whole compilation, wherever it stands: for the program, and for the modules that are found for it or given with
`--prelude`. One that stands in such a module holds for the program too.

### Texts of several compilations

An operation takes the checks of the text it stands in, also where the optimiser puts it into another routine. That
matters where texts were compiled apart, as below.

### Modules compiled by themselves

Such a module keeps the checks of its own compilation. The pragmats of a program do not reach it.

### In a session

It holds from its input on. What an earlier input declared keeps the checks of that input ([repl.md](../repl.md)).

### `ELEM` and the packing of bytes

`ELEM` of bytes and `bytes pack` are routines of the standard prelude. A pragmat in a session, or in a module compiled by
itself, does not reach them.

They have the checks of the session's command line, or those of the program.

## Real arithmetic

With `ieee`, infinities and NaNs go on, as with `--check=no-real`. With `trap`, which is the default, they are failures.
[floating.md](../floating.md) describes both.

## Foreign libraries

The program needs the library NAME, as the linker knows it. The wrappers link it, and the interpreters load it.
[foreign.md](../foreign.md) has more.

## `stop`

The postludes of the modules that are open are elaborated at a `stop` too, as at `fin`. [modules.md](../modules.md)
describes postludes.

## Stacks

```algol68 program
PR main stack 512M PR
BEGIN
  PROC depth = (INT n) INT: (n = 0 | 0 | 1 + depth (n - 1));
  print ((whole (depth (50 000), 0), newline))
END
```
```output
50000
```

| Pragmat | Whose stack |
|---|---|
| `PR main stack SIZE PR` | the program's own |
| `PR task stack SIZE PR` | that of a task (`DPAR`, `DPAR FOR`, `ASYNC`), and of a constituent of `PAR` |

### The size

Digits, perhaps with a point, and then `K`, `M`, `G` or `T` in capital or small letters. Without a letter they are
bytes.

It goes from 64K to 1T. Anything else is `E-SYN-58`.

### Who may ask

The program and every module. The largest request counts, and a program that asks for less than one of its modules is
told by the warning `W-stack`.

### With a request

The program runs on a stack of its own of that size, whatever the limit of your shell is.

### Without a request

The program runs on the stack that the system gives, and a task has 256M.

### On the reference interpreter

It has no such stacks, but a [depth of calls](variables.md#the-depth-of-calls). A request can raise it.

### In a session

The stacks are fixed when the session starts. An input that asks for one is told by `W-stack`. Set the
[variables](variables.md#stacks) instead.

## How this is checked

| Check | What it holds |
|---|---|
| `tests/run/pragmat_unknown.a68` | pragmats that are passed over |
| `tests/tools/stacks-check.py` | the stacks |
| `make check-docs` | the examples of this document |
