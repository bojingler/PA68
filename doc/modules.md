# Modules: finding, elaborating and compiling them

A module holds declarations under a name, and a program reaches them through an access clause.

The facility is that of Lindsey and Boom; `spec/modules.md` defines it. This document says what a program's author meets
in practice.

## An access clause

```algol68 program
BEGIN
  MODULE Counter = DEF
    INT n := 0;
    PUB PROC bump = INT: n +:= 1
  FED;
  ACCESS Counter BEGIN bump; bump; print ((whole (bump, 0), newline)) END
END
```
```output
3
```

- What a module marks `PUB` is seen in the clause behind `ACCESS` and nowhere else.
- What the module itself accesses is its own affair, unless its head says `ACCESS PUB`.
- An access clause stands wherever `BEGIN ... END` may, also in a cast: `INT ACCESS Counter (bump)`.
- The mode in front of such a cast is looked up around the access clause, not in the module.

### Pure routines and deterministic bodies

A module is checked like the program. A pure routine or a deterministic body applies a module's variables, routines and
operators under the same rules as the program's own (`doc/purity.md`).

## How a module is found

The compiler looks for a module that a program accesses and that nothing given to the compiler declares. Every tool that
reads a program does this, and a session does it at every input.

### The file and the search order

The module `Shapes` is the file `shapes.a68` or `shapes.a68.md`: its name in small letters. The first such file that
declares the module is taken, in this order:

1. the working directory;
2. the directory of the program;
3. the directories of `-I DIR` and `-L DIR`, in the order given;
4. the directories of the environment variable `PA68_LIB`, separated by colons;
5. the directory `lib` beside the directory of each prelude: of the standard prelude, which is the library of the
   installation, and of every file given with `--prelude`.

A file of the right name that declares something else is passed over. So a program in `rows.a68` may access the
library's `ROWS`.

The modules that a module accesses are looked for in the same way.

### An example

```algol68 module shapes.a68
MODULE Shapes =
DEF
  PUB PROC square = (REAL side) REAL: side * side
FED
```

```algol68 program area.a68
ACCESS Shapes BEGIN print ((fixed (square (1.5), 0, 2), newline)) END
```
```output
2.25
```

```sh run
mkdir -p mylib && mv shapes.a68 mylib/
"$PA68"/pa68nc -I mylib area.a68 -o area && ./area
```
```output
2.25
```

### What goes wrong

- A module that nobody declares is `E-MOD-2`. The message lists the directories searched.
- A module that accesses itself, directly or through others, is `E-MOD-8`.

### Giving a module yourself

A module may also be given with `--prelude FILE`. What is given is not looked for, and it is still seen only through
access clauses.

## The hint for a name that is not declared

A program that applies a routine of the library without an access clause is refused, and the message names the module:

```algol68 refused E-ID-2
BEGIN print ((is_lower ("a"), newline)) END
```

The message is `identifier islower is not declared; the library module CHARS publicizes it (ACCESS CHARS)`. The hint
declares nothing. It says which access clause to write.

### Which names get a hint

- Identifiers and mode indications do. Where several modules publicize the name, the message lists them all.
- Operators do not. The message of an operator that fits nothing (`E-MODE-127`) is about its operands.
- A program read with `--report` gets none, because `ACCESS` is no word there.

### Where hints come from

They come from an index, the file `modules.index` in a directory of the search order above. A directory without an index
gives no hints.

A module is named only where an access clause would find it.

### An index for your own library

A library of your own gets hints with an index of its own. From the repository:

```sh fragment
python3 rt/lib/gen_index.py --lex pa68lex --ident pa68ident --out DIR/modules.index DIR
```

It reads the `.a68` files of `DIR` whose text begins with `MODULE`, but no `.a68.md` files.

## When a module is elaborated

The access clause that names a module elaborates it. A module that no access clause names is never elaborated, also when
its file was given.

### The steps

`ACCESS A, B clause` goes through these steps:

1. `A` is elaborated, and before it the modules that `A` accesses and that are not elaborated yet.
2. `B` is elaborated in the same way.
3. The clause is elaborated and yields.
4. The modules are given up in the inverse order. One with a `POSTLUDE` has it elaborated then.

```algol68 program
BEGIN
  MODULE Log = DEF
    print (("log opened", newline));
    PUB INT lines := 0
  POSTLUDE
    print ((whole (lines, 0), " lines", newline))
  FED;
  ACCESS Log BEGIN lines +:= 1; print (("working", newline)); lines +:= 1 END;
  print (("done", newline))
END
```
```output
log opened
working
2 lines
done
```

### Every access clause makes its own

An access clause does this wherever it stands: in a routine at every call, in a loop at every turn. Every time, the
module has storage of its own.

State that is to last belongs to a module accessed around the whole program.

```algol68 program
BEGIN
  MODULE Counter = DEF INT n := 0; PUB PROC bump = INT: n +:= 1 FED;
  PROC twice = INT: ACCESS Counter (bump; bump);
  print ((whole (twice, 0), " ", whole (twice, 0), newline));
  ACCESS Counter BEGIN
    TO 3 DO bump OD;
    print ((whole (bump, 0), newline))
  END
END
```
```output
2 2
4
```

### An access clause inside another

Inside an access clause that has a module elaborated, a further access clause of that module elaborates nothing again.

### The cheap form

It is the access clause around the program. The module's storage is laid out once for the run, and its routines are
called directly.

A module accessed anywhere else hands its declarations to the clause each time.

## Postludes, `stop` and `fin`

### When a postlude is left out

A postlude is elaborated when the access clause has yielded. These ways out of the clause leave the postlude out:

- a jump out of the clause;
- a jump to `stop`;
- a failure.

### Ending a program with its postludes

PA/68 adds two ends of a program that do elaborate the postludes:

- a jump to the label `fin`, from anywhere;
- `stop` itself, in a program that holds the pragmat `PR stop: revoke PR`.

```algol68 program
BEGIN
  MODULE Log = DEF PUB INT lines := 0 POSTLUDE print ((whole (lines, 0), " lines", newline)) FED;
  ACCESS Log BEGIN
    lines +:= 2;
    GOTO fin;
    print (("not reached", newline))
  END
END
```
```output
2 lines
```

### What such a postlude can no longer do

The jump ends the program before the postludes run. In a postlude, therefore:

- an event routine of the program that transput would call fails with `F-scope`;
- a jump back into the program fails with `F-scope`;
- the other constituents of a parallel clause do not run again.

What the modules declare stays alive until their postludes are done.

## How long the declarations of a module live

What a module declares belongs to the elaboration that made it. A value may leave the access clause; a name or a routine
of the module may not.

```algol68 fails F-scope
BEGIN
  MODULE Counter = DEF PUB INT n := 0 FED;
  REF INT kept = ACCESS Counter (n);
  kept := 1
END
```

### Between two modules

The later one is the newer one:

- the second module of one access clause is newer than the first;
- a module is newer than the modules its head accesses.

A variable of the older module must not keep a name or a routine of the newer one (`F-scope`). The access clause around
the program is excepted.

A routine that the newer module makes over nothing but what the older one declares is as old as the older one. In the
cheap form, the older one may keep it.

### A routine handed to a module

A routine text that you write in the access clause lives as long as the newest thing it applies.

- If that is only what the modules declare, the module may keep the routine for its postlude.
- If it applies something of the clause itself, the module may not.

## Modules declared in a program

A module need not be a file. It may stand among the declarations of any range: in the program, in a routine, in a loop,
in another module's prelude.

- It is seen in the whole of that range, and it hides a file's module of the same name.
- Its text may use what the ranges around it declare. A module in a routine reads the routine's parameters.
- A module that is accessed before its declaration has been elaborated is a failure (`F-undefined-value`).

### A module in a module

A module may publicize a module. Whoever accesses the outer one may access the inner one, and each access of the inner
one makes a new one inside the same outer one:

```algol68 program
BEGIN
  MODULE Shop = DEF
    PUB INT till := 0;
    PUB MODULE Basket = DEF
      INT items := 0;
      PUB PROC buy = (INT price) INT: BEGIN till +:= price; items +:= 1 END
    FED
  FED;
  ACCESS Shop BEGIN
    ACCESS Basket (buy (3); buy (4));
    ACCESS Basket (print ((whole (buy (5), 0), " in this basket", newline)));
    print ((whole (till, 0), " in the till", newline))
  END
END
```
```output
1 in this basket
12 in the till
```

## What is refused

| Where | Code | What to write |
|---|---|---|
| an access clause in the text of a parallel constituent, or directly in a format text or a bound | `E-MOD-14` | the access clause around it, or a routine that holds the access clause |
| a mode of a module whose bound declares, loops, generates locally, holds a routine text or applies its own mode, applied in the text of another module that is not accessed around the program | `E-MOD-14` | access both modules around the program |
| a module declared at the prompt of a session | `E-MOD-15` | a file, or a program run as a whole |

The first row is about access clauses that elaborate a module. One for a module that is elaborated already is fine
there.

## Modules in a session

In a session of `pa68i` a module is elaborated when an input first accesses it, and it stays for the session. Its
postlude is elaborated when the session ends. `doc/repl.md` describes sessions.

## Modules compiled by themselves

`pa68nc -c` compiles a module to an object and writes its interface, `scale.pa68i`, beside it. A program that finds the
interface uses it in place of the source, and the wrapper links the object:

```algol68 module scale.a68
MODULE Scale = DEF PUB PROC twice = (INT x) INT: 2 * x FED
```

```algol68 program use_scale.a68
ACCESS Scale BEGIN print ((whole (twice (21), 0), newline)) END
```
```output
42
```

```sh run
"$PA68"/pa68nc -c scale.a68 -o scale.o
mkdir -p src && mv scale.a68 src/
"$PA68"/pa68nc use_scale.a68 -o use_scale && ./use_scale
```
```output
42
```

### What to know about them

- An interface is taken before a source, wherever on the search order each of them lies.
- The reference interpreter and the sessions run the source that the interface holds.
- The interface says of every pure routine whether it was checked or is trusted:
  [Functions that are taken for pure](foreign.md#functions-that-are-taken-for-pure).
- An object that was compiled against another interface than the one there is refused (`E-MOD-9`): compile it again.
- Such a module can be accessed around the program only (`E-MOD-14` elsewhere).
- What an interface cannot describe is [`E-MOD-21`](diagnostics/modules.md#e-mod-21).

[Making and running programs](options/programs.md#modules-compiled-separately) has the switches, and what is refused.

## How this is checked

| Check | What it holds |
|---|---|
| `make check-docs` | the examples of this document, on the reference interpreter and natively |
| `tests/mod` | the search, the elaboration, the postludes and the lifetimes |
| `tests/sep`, with `make check-sep` | the modules compiled by themselves |
| `make check-modgen`, `make check-modlife` | generated programs, compared with a model of the facility |
| `tests/run/fail_library_hint.a68`, `tests/repl/library_hint.in` | the hints |
