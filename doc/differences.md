# What PA/68 leaves out, and what it adds

What you may look for in the Report or in the specification and not find, with what to write instead; and what PA/68
accepts beyond the Report. `doc/diagnostics.md` explains the codes.

## Constructs that are refused

Each is refused before the program runs. For each there is another way to write the program, on every engine.

| Construct | Code | Write instead |
|---|---|---|
| an access clause that elaborates a module in a constituent of `PAR`, in a format or in a bound | `E-MOD-14` | the access clause around the program, or a routine that holds it |
| a module compiled by itself, elaborated anywhere but once in the program | `E-MOD-14` | the access clause around the program |
| a mode with a routine for its bound, applied in another module that is elaborated more than once | `E-MOD-14` | an access clause where the mode is applied |
| such a mode, publicized by a module compiled by itself | `E-MOD-21` | the bound named before the mode |
| a module that a module compiled by itself publicizes | `E-MOD-21` | both modules in files of their own |
| such a mode, declared outside an `ASYNC` clause or a pure routine and applied inside | `E-EFF-100` | the mode declared inside, or its bound named before |
| a module declared at the prompt of a session, or inside a module that is run by itself | `E-MOD-15` | a module in a file |
| a list of what to import, `ACCESS M [x, y]` | `E-SYN-23` | `ACCESS M`, nested if names clash |

### An access clause that elaborates a module

A constituent of a parallel clause cannot elaborate a module itself:

```algol68 refused E-MOD-14
BEGIN
  MODULE Count = DEF INT n := 0; PUB PROC up = INT: n +:= 1; SKIP FED;
  PAR (ACCESS Count (print ((whole (up, 0), newline))), SKIP)
END
```

A routine that the constituent calls can:

```algol68 program
BEGIN
  MODULE Count = DEF INT n := 0; PUB PROC up = INT: n +:= 1; SKIP FED;
  PROC one = VOID: ACCESS Count (print ((whole (up, 0), newline)));
  PAR (one, SKIP)
END
```
```output
1
```

The same holds for a replicator in a format. For the bound of a row, give the value a name before the declaration.

An access clause around the whole program elaborates the module once, before the constituents begin. They share it then:

```algol68 program
BEGIN
  MODULE Count = DEF INT n := 0; PUB PROC up = INT: n +:= 1; SKIP FED;
  ACCESS Count (PAR (print ((whole (up, 0), newline)), SKIP))
END
```
```output
1
```

### A module compiled by itself

A module compiled with `pa68nc -c` is elaborated once in a run, by an access clause of the program that is itself
elaborated once. In a routine or a loop the clause is `E-MOD-14`, whatever calls the routine.

Put the access clause around the program. Or take the value once at the outer level, and use its name inside:
`INT digits = ACCESS WIDTHS (width);`.

An interface cannot describe a mode with a routine for its bound, nor a module that the module publicizes: `E-MOD-21`.
Name the bound first, as below, and give each module a file.

### A mode with a routine for its bound

The bound of a mode becomes a routine when it declares something, loops, generates locally, holds a routine text or
applies its own mode again. It then belongs to the place where the mode is declared.

An `ASYNC` clause or a pure routine may outlive that place, and does not apply such a mode:

```algol68 refused E-EFF-100
BEGIN
  INT n = 3;
  MODE ROW = [1 : (INT k = n + 1; k)] INT;
  FUT INT length = ASYNC (ROW r; UPB r);
  print ((whole (AWAIT length, 0), newline))
END
```

Name the value of the bound before the mode:

```algol68 program
BEGIN
  INT n = 3;
  INT size = (INT k = n + 1; k);
  MODE ROW = [1 : size] INT;
  FUT INT length = ASYNC (ROW r; UPB r);
  print ((whole (AWAIT length, 0), newline))
END
```
```output
4
```

The units of a `DPAR` and the body of a `DPAR FOR` may apply such a mode: whoever began them waits for them.

### A mode of another module

A module that is declared inside a program, or accessed in a routine or a loop, is elaborated at every access. Its text
does not apply such a mode of another module:

```algol68 refused E-MOD-14
BEGIN
  MODULE Lines = DEF INT n = 3; PUB MODE LINE = [1 : (INT k = n + 1; k)] CHAR; SKIP FED;
  MODULE Pages = ACCESS Lines DEF PUB PROC width = INT: (LINE l; UPB l); SKIP FED;
  ACCESS Pages (print ((whole (width, 0), newline)))
END
```

Access the module where the mode is applied. A module in a file that the program accesses once may apply such a mode.

```algol68 program
BEGIN
  MODULE Lines = DEF INT n = 3; PUB MODE LINE = [1 : (INT k = n + 1; k)] CHAR; SKIP FED;
  PROC width = INT: ACCESS Lines (LINE l; UPB l);
  print ((whole (width, 0), newline))
END
```
```output
4
```

### Names of two modules that clash

An access clause makes everything visible that a module publicizes. There is no list of what to import, and an import
gets no other name.

Where two modules publicize one name, put the access clauses inside each other. The inner one is seen:

```algol68 program
BEGIN
  MODULE Left = DEF PUB INT side = 1; SKIP FED;
  MODULE Right = DEF PUB INT side = 2; SKIP FED;
  ACCESS Left BEGIN
    INT left = side;
    ACCESS Right (print ((whole (left, 0), " ", whole (side, 0), newline)))
  END
END
```
```output
1 2
```

### Profiles

The profile belongs to the whole program. A module has none of its own: it is always text of the extended language.
With `--report` a program is read in the language of the Report, and it accesses no module.

## Stropping

Programs are written in upper stropping, or in point stropping with `--point`. Reserved words in small letters (RES
stropping) are read as identifiers.

Texts in GNU Algol 68's own stropping are read with `--supper`. Those that use its routines (`puts`) need `--gnu`
beside it.

## Tools that are not there

No program needs them, and none depends on them. A switch that a tool does not know ends it with status 2.

| Not there | What to do |
|---|---|
| diagnostics as JSON | read the lines `FILE:LINE:COLUMN: error CODE: MESSAGE` |
| a switch that makes warnings errors | look for `: warning W-` on the standard error |
| recording a run, and replaying it | write with `DPAR` and `ASYNC`: their results are the same in every run |
| a list of the failures of futures that nobody awaited | `AWAIT` the future: its failure is told there |
| ALGOL 68 expressions in `gdb`, and the variables of a program compiled through C or of a session | print the values in the program |
| the strength of a coercion, and the classes of an instruction, in a dump | `pa68coerce` shows every coercion, `pa68ir` every instruction |

The code of a diagnostic keeps its meaning; the wording of the message may change. A message that belongs to no place in
a text begins with the name of the tool: `pa68nc: error E-MOD-9: ...`.

## Programs compiled through C

A program compiled with `pa68cc` or run with `pa68crun` has no garbage collector. What it takes from the heap stays
taken until it ends.

This is a limit of that engine alone. Compile a program that makes many rows with `pa68nc`: a native program has a
collector.

## C functions

### Functions with any number of arguments

A C function such as `printf` has no mode in ALGOL 68: the mode of a hole fixes the number of parameters. The compiler
cannot see that a symbol names such a function, and a real argument may arrive wrong.

Write a C function with fixed parameters that calls it, and declare that one.

### Many arguments, in the interpreter

The reference interpreter passes six integral and eight real arguments, and thirty-two words beyond them. A call with
more ends with `F-implementation`. Compiled programs pass any number.

### A fault inside a C function

A C function that reads or writes where it must not, or calls `abort`, ends the program by the signal of the system. The
line `E-RT-2` says before which call that was: [When a C function fails](foreign.md#when-a-c-function-fails).

## What PA/68 accepts beyond the Report

### A program without `BEGIN` and `END`

In the Report a particular program is an enclosed clause. PA/68 also takes a series without the brackets around it:

```algol68 program
INT n = 3;
print ((whole (n, 0), newline))
```
```output
3
```

Such a text may also end with a declaration, which between `BEGIN` and `END` is `E-SYN-42`.

### A semicolon before a closing symbol

In the Report a semicolon stands between two units. PA/68 takes one that has no unit behind it as if it were not there,
and says so in a warning:

```algol68 warns W-separator
BEGIN
  INT n = 3;
  print ((whole (n, 0), newline));
END
```
```output
3
```

### The other extensions

| Extension | Described in |
|---|---|
| deterministic parallelism, futures, pure routines | `spec/foundation_specification.md` |
| modules | `spec/modules.md` |
| C functions | `spec/foreign_interface.md`, `doc/foreign.md` |
| vector storage | `spec/vec.md`, `doc/vec.md` |

`spec/conformance.md` lists every construct of the specification with its state.
