---
name: pa68
description: Writing, reviewing and running ALGOL 68 programs and tools with PA/68, an implementation of the Revised Report with deterministic parallel extensions, modules, calls of C and vector storage for graphics processors. Covers the tools and their switches, the house style, the Report's idioms, the traps the compiler refuses or a run reveals, what costs time and storage on PA/68's engines, and where the specification and the documents say more. Load it before writing, reviewing or running .a68 or .a68.md files with PA/68.
---

# Writing ALGOL 68 with PA/68

PA/68 implements ALGOL 68 as the Revised Report defines it (cited here as RR and a section, `RR 3.4.2`), with a few
meanings fixed where the Report leaves a choice, and with extensions: deterministic parallel clauses (`DPAR`,
`DPAR FOR`), futures (`ASYNC`, `FUT`, `AWAIT`), pure routines (`PURE PROC`), the module facility of Lindsey and
Boom (`MODULE`, `ACCESS`, `PUB`), calls of C functions (`NEST C`) and vector storage that a graphics processor
may compute on (`VEC`). Write it the way the Report writes its own
standard prelude: small routines, predicates with names, choice clauses that follow the shape of the data.

This file is the core. Read the others of this skill when the program needs them:

| File | When |
|---|---|
| `reference/idioms.md` | a program for each of the Report's idioms below |
| `reference/traps.md` | each trap below with the text that shows it and what PA/68 says |
| `reference/parallel.md` | `PAR` and semaphores, `DPAR`, `DPAR FOR`, futures, pure routines, what a body may do |
| `reference/modules.md` | modules, access clauses, postludes, files found by their names, the library modules (`TEXTS`, `PARALLEL`, `CHARS`, ...) |
| `reference/foreign.md` | calling C: holes, modes that map, names and rows lent to a call, texts for C, libraries |
| `reference/transput.md` | files, books, channels, events, formats, numbers as text, the lines of an output |
| `reference/debugging.md` | a program in `gdb`: variables, modes, tasks |
| `reference/vec.md` | `VEC`: what a device computes, how a row stays in `VEC` storage, attaching devices, testing |

Every complete program in this skill is compiled and run on two of PA/68's engines by `make check-skill`, and its
output is the one shown; a text shown as refused is refused with the code named; a command line is run as it
stands. A block marked as a fragment is a piece of a program. Paths such as `doc/options.md` or `rt/lib` are those
of the PA/68 repository.

## Compiling and running

`$PA68` stands for the directory of the tools (a build's `stage0`: `make` in the repository builds `../build/stage0`
unless `O=DIR` names another directory, or the `bin` of an installation). A tool takes the standard prelude from
where it is installed (`../share/pa68/prelude` beside its directory; a build directory has the same), so a command
line names only the program; `--standard FILE` gives another standard environment.

```algol68 program hello.a68
BEGIN
  print (("Hello, world", newline))
END
```
```output
Hello, world
```

```sh run
"$PA68"/pa68nc hello.a68 -o hello && ./hello
"$PA68"/pa68nrun hello.a68
"$PA68"/pa68run hello.a68
```
```output
Hello, world
Hello, world
Hello, world
```

| Tool | What it does |
|---|---|
| `pa68nc [switch]... FILE -o PROGRAM` | compiles natively (x86-64), assembles and links: the default way to make a program; leaves `PROGRAM.s` and `PROGRAM.o` beside it |
| `pa68nrun [switch]... FILE [argument]...` | the same into a temporary file, runs it with the words behind its file as its arguments and removes it |
| `pa68cc`, `pa68crun` | the same through C (needs the system's C compiler): `pa68cc FILE -o PROGRAM` leaves `PROGRAM.c`; no garbage collector, what the heap gives stays taken |
| `pa68run [switch]... FILE [argument]...` | the reference interpreter: the authority on failures; it checks everything, integral overflow included |
| `pa68i [switch]...` | a session: declarations and units typed one by one, each value shown; `--native` compiles every input |
| `pa68i [switch]... FILE`, `pa68jrun FILE` | a file as one input of a session (interpreted, or compiled) |
| `pa68c [switch]... FILE -o OUT` | the compiler alone: C text, or assembly where `--native` is given or `OUT` ends in `.s` |

The switches a program needs most (every tool answers `--help` with its own, and `--version`; an unknown switch is
refused with status 2; `doc/options.md` has them all):

- `--opt`: the optimiser (there are no levels). It puts a short routine in place of its call and copies a routine
  for the routines it is given; programs that call small routines in loops gain most.
- `--check=LIST`: names separated by commas, `no-` before a name switches it off, `all` and `none`. `bounds` (on by
  default), `overflow` (on in `pa68run` and `pa68i`, off in the compilers: integral arithmetic wraps there), `real`
  (on by default: an infinity or a value that is no number fails). `--check=no-bounds` drops subscript checks in
  compiled code: a wrong subscript then writes where it points (`i ELEM b` outside the width is then `FALSE`). The pragmat `PR check overflow PR` in the program
  sets the checks as the switch does (and after it).
- `-I DIR`: a directory where a module is looked for (`reference/modules.md`); `-L DIR`: one where a C library is.
- `--prelude FILE`, any number of times: a module the program uses, given (then it is not looked for).
- `--standard FILE`: the standard environment, where it is not the installation's; a packet of the standard
  environment given with `--prelude` is refused (`E-MOD-16`).
- `--ir-listing=FILE` (the compiler and its wrappers): the intermediate representation the compilation compiles,
  written to FILE with every source line before the instructions made from it, after the optimiser where `--opt` is
  given; a line the optimiser brought from another routine (a routine put in place of its call) is marked `from
  routine N`. `pa68ir --source FILE` prints the same.

```sh run
"$PA68"/pa68nc --opt --ir-listing=hello.lst hello.a68 -o hello
grep '^hello.a68:2 |' hello.lst
```
```output
hello.a68:2 |   print (("Hello, world", newline))
```

A session keeps what earlier inputs declared and shows the value of a unit:

```sh run
printf 'INT x := 3\nPROC f = (INT n) INT: n * x\nf (5)\n' | "$PA68"/pa68i --prompt= | grep -o '[+-][0-9]*'
```
```output
+15
```

In a session an input is kept where it runs to its end. One that fails, or that `GOTO stop` or `GOTO fin` ends, is
dropped: what it stored into earlier declarations keeps working, nothing sees what it declares, and the checks it
switched end with it. A module found for an input stays the session's where its elaboration completed, whatever
becomes of the input, and keeps the text it was elaborated from; one whose elaboration failed is found and elaborated
again by the next input that accesses it. `PR check LIST PR` holds from its input on, and an operation keeps the checks of the input
whose text it is; a `POSTLUDE` in an input is refused (`E-MOD-22`); `posix_exit (n)` (with `--gnu`) ends the whole
session with status n (modulo 256), as it ends a program. `doc/repl.md` has the rest.

The status a tool or a program ends with: 0 done; 1 the program failed (a line `error F-...` on the standard error);
2 the command line (an unknown switch, a file that cannot be opened); 3 the text is refused (lines `error E-...`);
70 a limit or a fault of the implementation (`F-implementation`; also a build for x86-64-v4, the default, started
on an older processor, which says so); 71 out of stack or memory (`F-resource-exhaustion`); 72 every constituent of
a parallel clause halted (`F-deadlock`). A warning (`warning W-...`) never changes the status.

A compiled program has the stack its shell gives it (8 MiB by default): a recursion a million calls deep ends there
with `the stack is exhausted`. A program says what it needs: `PR main stack SIZE PR` for the main program, `PR task
stack SIZE PR` for a worker's and a parallel constituent's stack (256 MiB otherwise), SIZE digits with `K`, `M`, `G`
or `T` from 64K to 1T. A module may say so too: each stack is the largest any part of the program asks for.
`PA68_MAIN_STACK` and `PA68_TASK_STACK` override them when the program starts; the tools take their own.

```algol68 program deep.a68
PR main stack 256M PR
BEGIN
  PROC depth = (INT n) INT: (n = 0 | 0 | 1 + depth (n - 1));
  print ((whole (depth (150000), 0), newline))
END
```
```output
150000
```

In a task (a unit of a `DPAR`, an iteration of a `DPAR FOR`, a future) the end of its
stack is that task's failure, `the stack is exhausted in task ...`: selected, propagated by `AWAIT` and dropped
where nobody awaits the task, as any failure. The last 16 KiB of a stack are the runtime's. The program ends instead
where the end comes inside the runtime or a C function deeper than the runtime keeps room for (natively 16 KiB below
the routine that called it; through C anywhere inside it).

A compiled program runs its parallel constructs on `PA68_WORKERS` threads, 1 unless the environment says otherwise.
`PA68_GC=verbose` reports what the collector did at the end of a run, `PA68_GC=sites` what was allocated, by
layout. A program made by `pa68nc -g` can be looked at in `gdb`: `break prog.a68:12`, `info locals`, `print a[3]`
(`reference/debugging.md`). The reference interpreter of an installation (`pa68run`, also a build's `stage1/pa68run`) gives back what a
program no longer uses and takes about 1.2 times the time of a build's `stage0/pa68run`, which keeps all it
allocates until it ends (a quarter of a kilobyte a call of a routine): give that one small inputs, and run long
computations compiled.

### The command line, the environment and the status of a program

The routines of the Report have no command line. Until PA/68 has its own, the GNU compatibility prelude
(`rt/prelude/ga68compat.a68`) gives a program `argc`, `argv (i)` (`argv (1)` names the program), `getenv`,
`posix_exit` and the descriptors of POSIX (`fopen`, `fgets`, `fputs`, `fclose`); `--gnu` takes it from the
installation beside the standard prelude. `getenv` is also a C function away (`reference/foreign.md`, `CTEXTS`).

```algol68 program args.a68 gnu
BEGIN
  FOR i FROM 2 TO argc DO print ((argv (i), newline)) OD;
  posix_exit (argc - 1)
END
```
```output
```

```sh run
"$PA68"/pa68nc --gnu args.a68 -o args
./args first second || echo "status $?"
```
```output
first
second
status 2
```

A tool that reads its standard input to the end lets the event routine of the logical file end jump out of the
loop (RR 10.3.1.3):

```algol68 program lines.a68
BEGIN
  INT lines := 0, characters := 0;
  on_logical_file_end (stand_in, (REF FILE f) BOOL: GOTO done);
  DO
    STRING line;
    read ((line, newline));
    lines +:= 1;
    characters +:= UPB line
  OD;
done:
  print ((whole (lines, 0), " lines, ", whole (characters, 0), " characters", newline))
END
```
```output
0 lines, 0 characters
```

```sh run
"$PA68"/pa68nc lines.a68 -o lines
printf 'alpha\nbeta\ngamma\n' | ./lines
```
```output
3 lines, 14 characters
```

## Where the language and the tools are written down

In the repository: `spec/foundation_specification.md` (the normative basis: the Report, the extensions, their
checks), `spec/manifest.md` (sizes, representations, what PA/68 does where the Report says "undefined"),
`spec/modules.md` (the module facility), `spec/foreign_interface.md` (calling C), `spec/vec.md` (vector storage),
`spec/observability.md`
(diagnostics, failures, checks); `doc/options.md` (every switch), `doc/libraries.md` (the library modules),
`doc/transput.md` (files and formats), `doc/floating.md` (reals), `doc/repl.md` (the session), `doc/vec.md` (devices). The Report itself
is not in the repository.

## Diagnostics

A diagnostic is one line, `file:line:column: severity CODE: message`; the column counts characters. Codes:

- `E-LEX-n`, `E-SYN-n`, `E-ID-n`, `E-MODE-n`: the text is refused by the lexer, the parser, identification, the
  modes and coercions; `E-CAP-n`, `E-EFF-n`, `E-PURE-n`: what a deterministic body or a pure routine may not do;
  `E-MOD-n` modules; `E-FFI-n` calls of C. Status 3, and no program is made.
- `W-word`: a warning, the program is made. `W-scope` (a scope that may be violated at run time; the run checks
  it), `W-conformity` (a conformity clause without `OUT` misses a constituent of its union), `W-separator` (a
  semicolon before a closing symbol), `W-hidden` (a nearer label, or a name of the library inside an access clause,
  hides a declaration of yours).
- `F-class`: a failure at run time, with the path of the task that failed (`in task main/DPAR FOR@prog.a68:38:5[11]`):
  `F-bounds`, `F-scope`, `F-integral-overflow`, `F-real-exception`, `F-division-by-zero`, `F-nil-dereference`,
  `F-undefined-value`, `F-transput`, `F-deadlock`, `F-resource-exhaustion`, `F-implementation`.

The families are explained in `spec/observability.md` (O-2.4, O-3); the codes of the extensions in
`spec/foundation_specification.md` (5.3.4 and 6), of modules in `spec/modules.md` (section 8), of C calls in
`spec/foreign_interface.md` (section 10), of format texts in `doc/transput.md`. The message itself says what is
wrong and names the rule of the Report.

## What PA/68 fixes where the Report leaves a choice

- Sizes: `INT`, `BITS` are 64 bits, `REAL` is binary64, `COMPL` two of them. Integers and bits have three
  `SHORT` sizes (8, 16, 32 bits) and `LONG` of 128 bits; `LONG LONG` is as wide as `LONG` and another mode. Reals:
  `SHORT REAL` binary32, `LONG REAL` the x87 format of 80 bits, `SHORT SHORT REAL` FP8 (E4M3) and
  `SHORT SHORT SHORT REAL` FP4 (E2M1); a complex number has two reals of its size, each rounded once after an
  operation, and an integer widened to FP8 or FP4 is rounded too (17 is 16; beyond the format a real overflow). A
  formula of a real and an integer of its size widens the integer to that real first, as the Report writes it
  (`SHORT 1.0 + SHORT 16777217` is 16777216, `1.0 + 9007199254740993` is 9007199254740992); at FP8 and FP4 it takes
  the integer at its exact value instead and rounds the result once (`SHORT SHORT 0.5 + SHORT SHORT 17` is 18,
  `SHORT SHORT 448.0 = SHORT SHORT 463` is `FALSE`, a comparison with `SHORT SHORT 1000` is no failure): write the
  cast, `x + SHORT SHORT REAL (k)`, for the Report's widening there. The
  fixed-width names `INT8` to `INT128`, `BITS8` to `BITS128`, `REAL32`,
  `REAL64`, `REAL80` are the same modes. `CHAR` is a Unicode scalar value (`max_abs_char` is 1114111); sources are
  UTF-8, and a malformed sequence, in a comment, a string or the prose of a Markdown source too, is `E-LEX-100`, as is
  the replacement character U+FFFD itself: a string writes it `'(uFFFD)` (`reference/traps.md`).
- Integral arithmetic wraps (two's complement) unless `--check=overflow`, under which a wrap is
  `F-integral-overflow`; so does `SHORTEN` of an integer that the shorter size cannot hold (it keeps the low
  bits; `SHORTEN` of bits always keeps the last bits). The reference interpreter checks it by default, so a
  program that overflows fails there and runs on compiled.
- An integer raised to a negative power has no value: `2 ** -1` is `F-undefined-value`, under every check set.
- `ROUND` rounds half away from zero: `ROUND 2.5` is 3, `ROUND -2.5` is -3.
- A real operation whose result is infinite or no number fails (`F-real-exception`, `F-division-by-zero`), and so
  does a complex one with such a part; zero to a negative power is a division by zero, also for a complex zero.
  `--check=no-real` or the pragmat `PR real exceptions ieee PR` lets such values propagate; a NaN, and a complex
  number with a NaN part, is unequal to everything, itself included (`z = z` is false, `z /= z` true). The elementary
  functions (`sqrt`, `exp`, `ln`, `sin`, ...) are correctly rounded and give the same bits on every engine.
- The bounds of a row assigned to a row name must be those of the name; that check belongs to `bounds`.
- A semicolon before a closing symbol (`print (x); END`) is taken as absent, with `W-separator`.
- A scope violation that the compiler can see is a warning `W-scope` and is checked at run time (dead code must not
  stop a program); a name made by a heap generator is older than every range of the program, so a routine that
  applies a declaration of the program cannot be assigned to it (`F-scope`, below).
- A jump to `stop` elaborates no postlude of a module; a jump to the label `fin` does, and so does `stop` in a
  program that holds the pragmat `PR stop: revoke PR` (`reference/modules.md`).
- `associate` takes a `REF STRING` beside the Report's rows of characters; a `FILE` copied by assignation copies
  its event routines; an event routine whose environ has ended fails where the file calls it (`F-scope`); a write
  the system refuses (a full device) fails with the system's text (`F-transput`). `reference/transput.md`.
- A C function sees zeros in the padding of the structures it is given (`reference/foreign.md`).

## House style

- UPPER stropping: reserved words, standard modes and word operators in capitals (`BEGIN`, `INT`, `ABS`, `MOD`,
  `ELEMS`). A bold word begins with a capital and goes on with letters of either case, digits and underscores; its
  identity is its letters folded to capitals with the underscores taken out, so `LexResult`, `Lexresult` and
  `LEXRESULT` are one mode. Write a mode or an operator that the program declares as `CamelCase` (`Node`,
  `LexResult`) and a word operator of its own in capitals (`MAX`, `NORM`).
- Everything else (identifiers, field selectors, labels) is lower case with digits and underscores: `max_value`,
  `x2`, `get_good_line`. Blanks and underscores inside a tag do not count (`max_value`, `max value` and `maxvalue`
  are one identifier, which a diagnostic names `maxvalue`); write the underscores, never the blanks. The
  standard environment's names are written so too: `max_int`, `on_logical_file_end`, `stand_out`, `char_number`
  (and `new_line` is `newline`).
- Comments: `{ ... }` (they nest) or `# ... #` inline; a comment over several lines at the head of a file, a module
  or a routine is `COMMENT ... COMMENT`. `CO ... CO` is read too.
- One statement a line where it reads well; a comment at a routine that says what it yields.
- A source may be a Markdown document: a file named `NAME.a68.md` (or whose first line is three backquotes and
  `markdown`) is prose, and its code blocks marked `a68`, `algol68`, `pa68` or nothing are the program. Reserved
  words there may be written as bold lower case (`**begin**`, `**int**`); put blanks around the power operator `**`.
  The prose is UTF-8 as the program is: a malformed sequence there (a document saved in Latin-1) is `E-LEX-100` too.
- `pa68restyle --check FILE...` says which files are not in this form (status 1); `pa68restyle FILE` rewrites them.

## The Report's idioms

Programs for each of these are in `reference/idioms.md`.

- A choice on a small integer code is a case clause, the alternatives in the order of the codes
  (`CASE kind IN print_part, read_part OUT unknown_part ESAC`): three `ELIF`s that compare one subject with
  constants are a case clause waiting to be written. A choice on a united value is a conformity clause that names
  every constituent, those that share a treatment under one specifier (`(UNION (INT, REAL) n): ...`).
- A ladder of different tests is `IF ... ELIF ... FI` where it does things and `(c1 | a |: c2 | b | d)` where it
  yields a value; a choice that yields a value is an expression (`x := (p | 1 | 0)`, not two assignations).
- Names that take one value take it in one chained assignation, `low := high := 0` (an assignation yields its name;
  the chain is read from the right). Chain names and values only, never a call.
- A condition of any weight is a routine yielding `BOOL` whose name is the question (`line_ended (f)`), so that the
  call reads as a sentence; the negative is `NOT` at the call, and a predicate assigns to nothing outside itself.
- A value that needs intermediate results is declared with a closed clause as its source: the intermediates are
  identities of the block, its last unit is the value, and the identity says that the value is final.
- A routine that may yield a value or fail, or one of several kinds of value, says so in its mode with a union that
  the caller takes apart by a conformity clause: no sentinel, no flag, no `NIL` to test
  (`MODE Result = UNION (REAL, STRING)`). "An index, or one of a few special states" is such a union too, never an
  integer with reserved negative codes. `UNION (M, VOID)` with `EMPTY` is the optional value. Uniting happens in
  strong positions (an assignation's source, a parameter, a yield, an identity with its declarer) only.
- A choice clause whose alternatives are names of one mode yields a name: `(x > 0 | positives | negatives) +:= 1`.
- When a code decides which action is done, the actions are a row of routines indexed by the code (an
  interpreter's handlers by their opcode, one routine that reports an unknown code in the empty slots): the
  subscript selects, the call does. Keep `IF` or `CASE` where the conditions are irregular.
- Combine the mode constructors where the problem has the shape: rows of routines, routines yielding routines,
  structures with routine fields, unions of structures, references to rows of references. Linked data is a
  recursive mode, a tree a union of recursive structures walked by a conformity clause. Declare an operator where it
  reads better than a routine (`+` of points, `NORM`, `MAX`), a new word operator with its `PRIO`.
- Conditions crossed with actions (a scanner's states, a protocol, events) are a decision table: a row of entries,
  each a condition or an action with a rule string, and a small routine that performs the first rule whose
  conditions hold.

## Traps

Each of these has its example, with what PA/68 says, in `reference/traps.md`.

- `AND` and `OR` are operators: both operands are elaborated. Guard a subscript or a call with a brief conditional,
  `(i <= UPB a | a[i] = 3 | FALSE)`, not with `AND` (`F-bounds`).
- A `#` inside a `#` comment ends it, the word `COMMENT` inside a bold comment ends that one (`E-LEX-102` follows).
- An apostrophe in a string denotation is a string break (`E-LEX-105`): write messages without them. A string
  denotation stays on one line and has no escapes: `"a\nb"` is four characters. A quote in it is written twice
  (`"say ""hi"""`); a new line is `newline` in a transput list, `REPR 10` in a text.
- A program written for the Report or another compiler that declares one of PA/68's own words (`PURE`, `ASYNC`,
  `VEC`, `ACCESS`, `MODULE` ...) as a mode or an operator is read in the Report profile: give the tools `--report`.
- Bold words fold: a mode or a module named `In`, `Out`, `Fi`, `If`, `Long`, `Pure`, `Vec` or `Nest` is a reserved word
  (`E-SYN-14`; `E-SYN-53` for a word of PA/68's extensions, `E-MOD-1` for one of the module facility).
- No declaration behind a label of the same serial clause (`E-SYN-35`): what follows the label goes into a clause of
  its own.
- No label and no `EXIT` directly in the enquiry of a choice clause (behind `IF`, `ELIF`, `CASE`, `OUSE`, the opening
  parenthesis of a brief clause, `|:`) or in a `WHILE` part (`E-SYN-63`): a clause enclosed there keeps them
  (`WHILE (again: n +:= 1; n < 3) DO`). `EXIT` stands behind a unit, and the unit behind it has a label, or nothing
  reaches it (`E-SYN-41`).
- A clause is never empty: write `SKIP` (`E-SYN-41`); it ends with a unit, not with a declaration (`BEGIN INT k = 1
  END` is `E-SYN-42`). `SKIP` is a unit and no operand: `x + SKIP` is `E-SYN-45`.
- A structure of one field has no display (`E-MODE-110`): give it a maker routine.
- A variable and a generator take an actual declarer with bounds (`[1 : n] INT a`; `[] INT c;` is `E-MODE-136`); an
  identity, a parameter, a yield, a cast and a union's constituent a formal one without (`[1 : 3] INT x = ...` is
  `E-MODE-137`), and without `FLEX` (`PROC p = (FLEX [] INT a)` too; `STRING` there is `[] CHAR`); the declarer after
  `FUT` is formal everywhere (`FUT [1 : 3] INT f;` is `E-SYN-55`). An identity has no generator: `LOC INT x = 3` is `E-SYN-60`.
- `PROC f = ...`, `PROC f := ...` and an operation without a plan declare a routine: `PROC n = 3` is `E-MODE-147`
  (write `INT n = 3`). The identity form takes any routine (`PROC h = table[2]`); a procedure variable and an operation
  take a routine text, or their declarer (`PROC (INT) INT g := p`). `PURE PROC f := ...` is `E-SYN-59`.
- The name of an element or a part of a flexible row (a `FLEX` row, a `STRING` variable) is transient
  (`E-MODE-145`): use it where it stands, never `REF INT r = a[i]`, `a[i] +:= 1`, `read (a[i])` or `p (a[i])` for
  a `REF` parameter. An element of a fixed row is an ordinary name.
- A value of another size is not coerced (`LONG INT x := 1` is `E-MODE-110`): `LONG 1`, `LENG i`, `SHORTEN x`.
  `LONG LONG INT` is as wide as `LONG INT` and another mode. `SHORT BIN n` is a declarer: write `SHORTEN BIN n`.
  The sizes stop at `LONG LONG` and `SHORT SHORT SHORT` (`BYTES`: `SHORT SHORT`); one beyond is `E-SYN-61`, and
  `--fold-sizes` reads it as the longest or the shortest.
- A radix denotation (`16rff`) is a `BITS` value (`ABS 16rff` is 255); a denotation must fit its mode (`E-MODE-139`).
- A union is a set of two modes at least (`UNION (INT, INT)` is `E-MODE-103`), and no constituent is a name or a
  parameterless routine of another (`UNION (INT, REF INT)` is `E-MODE-138`). A conformity clause without `OUT` that
  misses a constituent does nothing for it (`W-conformity`); `OUT SKIP` says the omission is meant.
- Operators: a symbol that begins with `<`, `>`, `/`, `=` or `*` is dyadic (`E-ID-6`); two of one symbol in one
  range take operands that are not firmly related (`E-ID-7`); a priority is one digit from 1 to 9 (`E-SYN-40`). In
  one range a bold word is a mode, a module or an operator, one of them. The Report's operators are there in
  their ASCII spellings at every size: the power `**`, `UP` or `^`, `&` or `AND`, `~` or `NOT`, `%` or `OVER`,
  `%*` or `MOD`, `+*` or `I`; an operator takes operands of one size (`LONG INT` times `INT` is `E-MODE-127`).
- A brief choice clause is of one kind all through: an integral enquiry chooses among two units at least
  (`(k | a, b | c)`; `E-MODE-143`).
- Rows: the number of elements is `ELEMS a`, never `UPB a - LWB a + 1` (it wraps for bounds far apart, and a row
  without elements may have any bounds). Do not trim a row only to move its lower bound: read `a[LWB a + (i - 1)]`.
  A row assigned to a row name has its bounds (`[0 : 2] CHAR t := "abc"[@ 0]`; without the `[@ 0]` it is
  `F-bounds`). A row of rows (`[] [] INT`) is no row of two dimensions (`[, ] INT`): `2 UPB` of it fails. `FLEX`
  frees the number of elements, not their shape: `FLEX [1 : 0] [1 : 3] CHAR lines` takes rows of three characters
  only (`F-bounds`); make the elements flexible too where they must vary (`FLEX [1 : 0] STRING`).
- `REPR` of an integer that is no character (a surrogate, a number above `max_abs_char`) fails
  (`F-undefined-value`).
- Elaboration order: a declaration is elaborated where it stands, so a statement calls only what is declared before
  it (and the routines those call): an application that comes first is warned (`W-before`) where the compiler sees
  it and fails with `F-undefined-value` where it is elaborated; the units of a collateral clause and of a display come in an order the Report
  leaves open (put a side effect into an identity first); the parameters of a call and the operands of a formula
  are elaborated in an environ of their own, so a routine yields no name of its own locals (`F-scope`); a bound of
  a mode declaration is elaborated at every application of the mode; a name made by a heap generator is older than
  every range of the program, so a routine that applies a declaration of the program cannot be assigned to it
  (`F-scope`).
- A new variable and the elements of a new row hold zeros, `FALSE`, blanks or `NIL` until they are written; the
  Report leaves them undefined, and other implementations differ.
- `print (i)` writes an integer in `int_width + 1` positions with its sign: lay out through
  `whole (i, 0)`, `fixed (x, 0, 2)` and `float`. `fixed (0.5, 0, 2)` is `.50`, with no zero before the point.

## What costs time and storage on PA/68's engines

A value is a snapshot, a name is a place. What makes a new row:

- a row *variable* given where a value is wanted (a parameter of mode `[] M`, the source of an assignation): the
  row is copied, unless the routine is a pure one that only subscripts it (`reference/parallel.md`);
- an assignation to a flexible row, also one with the same bounds;
- a routine that yields a row (a local row is one block and the copy at the return);
- a character given where a string is wanted (it is rowed: `f (".")` makes a row at every call where
  `f (".e")` makes none; a routine that wants one marker takes a `CHAR`);
- every `+` of two strings, and `s := s + x`, `s := x + s`.

What makes none: an identity of a row and a trim of it, a parameter handed on, a local row filled element by
element and passed by its name (`REF [] CHAR`), an element assigned through a subscript, a plain structure
assigned into an element.

So:

- A string grows in place: `s +:= c` appends inside its block and doubles it when it is full, while
  `s := s + c` copies the whole string at every step (two hundred thousand characters: no time against 46 s).
- Text is laid out once: find its length, declare `[1 : n] CHAR r`, write every character once. A dozen `+` in
  a small routine are where its time goes.
- A value that exists only to be handed to one consumer is not built: give the consumer the pieces, as a row
  display (`emit (("movq ", name, ", %rax"))` for `PROC emit = ([] STRING pieces) VOID`); a single `STRING`
  argument rows to `[] STRING` by itself.
- A sequence grows into a buffer that doubles, with its count in an `INT` beside it: `REF [] M buf := HEAP [1 :
  16] M` and a fixed row of twice the size when it is full. A row whose elements are named and kept
  (`REF Frame f = frames[k]`) is such a fixed row, never a `FLEX` one (its element names are transient). A
  structure that many routines hold while it lives in a table is a `HEAP` structure, and the table a row of
  names, so that the table can grow under them.
- Pass the one row a routine needs, not a structure that holds many rows: a value parameter is copied whole.
  Pass a name (`REF`) where the routine changes the argument.
- A united value is as large as its largest constituent and the mark, wherever it is copied: a union that is passed
  and stored everywhere (an interpreter's value) holds a large, rare constituent by a name (`REF Wide`, made by
  `HEAP Wide := w` where the value is made and never assigned to afterwards).
- In a hot loop over a long row, hold the row as a value once (`[] CHAR s = text`) and pass that, or pass index
  ranges `(INT lo, hi)` instead of trims.
- A routine that is called for small inputs stays small: what it declares for its large case (local rows, a long
  written-out choice) is paid at every call, by the call that takes the short way too. Put the large case into a
  routine of its own; time a routine written for long rows at lengths 1, 2, 4 and 8.
- A membership test in an inner loop is a table (`[0 : 255] BOOL` for the small code points), not a call a
  character.
- A failure whose message is put together from strings goes into a routine that does nothing but fail, called
  from the hot routine: the optimiser then copies the hot routine into its callers without the message's strings.
  `pa68nc --explain-opt` says on the standard error what the optimiser did, routine by routine, with places.
- A number or a text that a loop changes hundreds of times is not made anew at each step: its owner declares a
  row, routines work on an index range of it and yield what leaves the range (a carry, a new length).
- An exponent or a count read from a text is not accumulated without a bound (`e := e * 10 + digit` wraps).
- Measure on a compiled program (not on the reference interpreter, whose time and storage are its own), with `PA68_GC=verbose` and
  `PA68_GC=sites` for the heap and `/usr/bin/time` for the largest resident set; compare within one table measured
  in one go.

## PA/68's extensions in brief

- `DPAR (u1, u2, ...)` runs its units as tasks and yields their values as a row or a structure; `DPAR FOR i TO n DO
  ... OD` yields a row of the bodies' values; `FUT M f = ASYNC (...)`, or `ASYNC IF ... FI` and any other enclosed
  clause, starts a computation and `AWAIT f` waits for its value. A body sees what it applies from outside as values,
  calls only pure routines, does no transput, and fails deterministically: the same failure on every run and at every
  number of workers. `reference/parallel.md`.
- `PURE PROC f = (REAL x) REAL: ...` is a routine whose text the compiler checks: no free variable, no effect.
- `VEC [1 : n] REAL` is a generator like `HEAP` whose rows a graphics processor may compute on: the whole-row
  operations of `ROWS` and the sums of `PARALLEL`, and in a program compiled natively with `--vec` the bodies of
  `DPAR FOR` loops (`pa68ir --vec-bodies FILE` says which), go to an attached device (`--vec=cuda`, `opencl`;
  `PA68_VEC`) where it computes them exactly and it pays. Values, failures and output never depend on it; with no
  device attached it is `HEAP`. A row stays in `VEC` storage only as long as it is not copied (a trim, a value
  parameter of a routine that is not pure). `reference/vec.md`.
- `MODULE M = DEF ... FED` and `ACCESS M BEGIN ... END`; a module `M` of its own file `m.a68` is found by its name,
  and may be compiled by itself (`pa68nc -c m.a68 -o m.o` writes the object and the interface `m.pa68i`).
  `reference/modules.md`, with the library: `ROWS`, `PARALLEL`, `RANDOM`, `KERNELS`, `TEXTS`, `CHARS`, `ENCODINGS`,
  `CTEXTS`.
- `PROC (REAL, INT32) REAL c_ldexp = NEST C "ldexp"` calls C; `PR link "m" PR` names a library.
  `reference/foreign.md`.
- The Report's parallel clause `PAR (a, b)` with semaphores runs its constituents as fibers of one thread, taking
  turns where one waits. `reference/parallel.md`.

## Programs written for another implementation

- A program for GNU Algol 68 takes its names (`puts`, `posix_exit`, the descriptors) with `--gnu`; one for the Report
  that uses a word of PA/68's own as a mode or an operator is read with `--report`.
- Algol 68 Genie stops at an integral overflow where PA/68 wraps: run such a program once with `--check=overflow`.
  Genie writes numbers in other widths: lay output out through `whole`, `fixed` and `float`, not plain `print`.
- PA/68 refuses what the Report does not allow and other implementations take: operands of mixed lengths
  (`E-MODE-127`: write `LENG`), a declaration behind a label (`E-SYN-35`), pictures without a comma between them
  (`E-SYN-46`), a size beyond the platform's (`E-SYN-61`; `--fold-sizes` reads it as the nearest).

## Testing a program

- Run it on the reference interpreter and natively, with and without `--opt`, under the same `--check` (the
  reference interpreter checks overflow by default, the compilers do not): the outputs must agree. A difference is
  a defect of the program (an undefined situation) or of PA/68.
- Run it with `--check=overflow` once: a wrap that is not meant shows.
- Compare against a plain loop written in the test, and work the expected output out apart before the first run.
- A test that a sum or a sort is right "bit for bit" needs values that tell: sums of small whole numbers are exact in
  any order. Put a value of another magnitude among them (`2.0 ** 53` among ones), zeros of both signs for a stable
  sort, and negative values.
- That something is made only as far as asked, or not made anew, does not show in a result: test it with a bound
  on time and storage.
- A compiled program writes its standard output into a file or a pipe in blocks (on a terminal by lines):
  `PA68_OUT_LINES=1` writes every line as it ends, for a peer that waits for lines. The program itself can tell
  nothing of it; `flush (f)` (an extension of PA/68) writes out what `f` holds when the program wants it seen.
