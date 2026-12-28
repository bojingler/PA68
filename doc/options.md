# The command line

Every switch of every tool, what the tools read and write, and the status they end with.

## Where to look

| Your question | Where |
|---|---|
| How is a command line read? | [below](#how-a-command-line-is-read) |
| Which tool takes which switch? | [below](#which-tool-takes-which-switch) |
| What do the checks do, and which are on? | [below](#the-checks) |
| What does a status mean? | [below](#the-status-a-tool-ends-with) |
| How is a program made, run and linked? | [options/programs.md](options/programs.md) |
| Under which checks and which engine was a program made? | [options/programs.md](options/programs.md#under-what-a-program-was-made) |
| What can a program's text ask for? | [options/pragmats.md](options/pragmats.md) |
| Which environment variables are there? | [options/variables.md](options/variables.md) |

## How a command line is read

```sh fragment
TOOL [switch]... FILE [the program's own arguments]
```

### Three forms of a switch

| Form | Example |
|---|---|
| alone | `--opt` |
| with the next argument as its value | `-o FILE` |
| with its value behind an equals sign | `--check=LIST` |

Switches may stand in any order, before or behind the file. Engines that run a program are the exception: every word
behind the file is the program's own.

### Files

Any argument that is no switch is a file: one program for the compiler, any number for a tool that dumps. A tool that
needs a file and gets none prints its usage line and ends with status 2.

A lone `--` ends the switches. What follows it is a file, also where its name begins with a dash. A dash alone is a
name.

### Help

Every tool answers `--help` with its usage and its switches, and `--version` with its version. A wrapper lists the
switches of the tool behind it too.

### What is refused

Each of these is one line on the standard error, and status 2:

- a switch that the tool does not take;
- a switch that needs a value and stands last;
- one that takes its value behind an equals sign, and has none.

## Which tool takes which switch

| Tool | What it is |
|---|---|
| `pa68c` | the compiler |
| `pa68run` | the reference interpreter |
| `pa68i` | the interactive engine |
| `pa68ir` to `pa68skel` | show what one pass of the front end makes of a program |

| Switch | pa68c | pa68run | pa68i | pa68ir | pa68effects | pa68scope | pa68coerce | pa68ident | pa68modes | pa68parse | pa68skel |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `--standard FILE` | x | x | x | x | x | x | x | x | x | | |
| `--prelude FILE` | x | x | x | x | x | x | x | x | x | | |
| `-I DIR`, `-L DIR` | x | x | x | x | x | x | x | x | x | x | x |
| `--gnu` | x | x | x | x | x | x | x | x | x | x | |
| `--supper` | x | x | x | x | x | x | x | x | x | x | |
| `--report` | x | x | x | x | x | x | x | x | x | x | x |
| `--point` | x | x | x | x | x | x | x | x | x | x | x |
| `--fold-sizes` | x | x | x | x | x | x | x | x | x | x | x |
| `-o FILE` | x | | | | | | | | | | |
| `-g` | x | | | | | | | | | | |
| `--native` | x | | x | | | | | | | | |
| `--target=TRIPLE` | x | | | | | | | | | | |
| `--runtime` | x | | | | | | | | | | |
| `--module` | x | | | x | | | | | | | |
| `--check=LIST` | x | x | x | x | | | | | | | |
| `--vec=LIST` | x | x | x | | | | | | | | |
| `--vec-memory=AMOUNT` | x | x | x | | | | | | | | |
| `--opt` | x | x | | x | | | | | | | |
| `--explain-opt` | x | | | | | | | | | | |
| `--cpu=NAME` | x | x | | x | | | | | | | |
| `--tune=ITEM,...` | x | x | | x | | | | | | | |
| `--trace` | | x | | | | | | | | | |
| `--prompt=TEXT` | | | x | | | | | | | | |
| `--more=TEXT` | | | x | | | | | | | | |
| `--count` | | | | x | x | x | x | x | | x | x |
| `--all` | | | | x | | | | | | | |
| `--vec-sites` | | | | x | | | | | | | |
| `--vec-bodies` | | | | x | | | | | | | |
| `--vec-texts` | | | | x | | | | | | | |
| `--ir-listing=FILE` | x | | | | | | | | | | |
| `--source` | | | | x | | | | | | | |
| `--version` | x | x | x | x | x | x | x | x | x | x | x |
| `--help` | x | x | x | x | x | x | x | x | x | x | x |

### The tools for source texts

| Switch | pa68lex | pa68restyle | pa68neutralize |
|---|---|---|---|
| `--count` | x | | |
| `--roundtrip` | x | | |
| `--gnu` | x | | |
| `--supper` | x | | |
| `--point` | x | x | x |
| `--extended` | x | | |
| `--no-modules` | x | | |
| `--report` | x | x | x |
| `--check` | | x | |
| `--stdout` | | x | |
| `--modes FILE` | | x | |
| `-o FILE` | | | x |
| `--version` | x | x | x |
| `--help` | x | x | x |

| Tool | What it does |
|---|---|
| `pa68lex` | shows the symbols of a text; with `--roundtrip` it tests that they give the text again |
| `pa68restyle` | rewrites sources in the house style |
| `pa68neutralize` | writes a source for GNU Algol 68, to the standard output or to the file of `-o` |

Three switches belong to `pa68restyle`:

- `--check` rewrites nothing. It names the files that are not in the style, and then ends with status 1.
- `--stdout` prints the result.
- `--modes FILE` names a file of spellings, a line `CAPITALS Spelling` for each mode.

## What is compiled

### The program

A file is a program, or a module to be checked by itself. One whose name ends in `.a68.md`, or whose first line says so,
is a Markdown document, and its code blocks are the program.

### The standard environment

No command line has to name it. A tool takes the standard prelude of its own installation, and with `--gnu` the
additions for GNU Algol 68 as well. A tool that finds none says so and ends with status 2.

`--standard FILE` gives another one. There are three such units:

| Unit | File | For |
|---|---|---|
| `STANDARD` | `rt/prelude/standard.a68` | every program |
| `GA68` | `rt/prelude/ga68compat.a68` | programs written for GNU Algol 68 |
| `JIT` | `rt/prelude/jit_pa68.a68` | the compiler's own sources |

With `--standard`, the additions for GNU Algol 68 must be named too.

A unit given so must define one of the three, or it is `E-MOD-17`. One that defines one of them and is given otherwise
is `E-MOD-16`.

### Modules

- `--prelude FILE` gives a module that the program uses. It is then not looked for.
- `-I DIR` and `-L DIR` name a directory in which modules are looked for. `-IDIR` and `-LDIR` are the same.

`-L` also tells the linker where the libraries of link pragmats lie. An empty name is refused.

[How a module is found](modules.md#how-a-module-is-found) has the whole search order.

### Modules compiled by themselves

`--module` compiles a module for linking. `-o` names its object, and the interface is written beside it. On a program it
changes nothing.

It is not taken together with `--report`, `--point` or `--supper`: whoever accesses the module reads it in the usual
way. A module text written in one of these stroppings is refused.

Most users write `-c` to a wrapper instead:
[Modules compiled separately](options/programs.md#modules-compiled-separately).

### The runtime's core

`--runtime` says that the file belongs to the core of the runtime. The Makefile uses it. No program needs it.

## How the text is read

Without a switch, reserved words and modes are written in capitals, and the words of the extensions and of modules are
reserved.

| Give | What it changes |
|---|---|
| `--gnu` | takes what GNU Algol 68 has beyond the Report |
| `--supper` | reserved words in small letters, and what `--gnu` takes in a text |
| `--point` | bold words behind a point: `.BEGIN` |
| `--report` | no word is reserved beyond those of the Report |
| `--fold-sizes` | a size that PA/68 lacks is read as the nearest one it has |

`--gnu`, `--supper`, `--point` and `--report` hold for the program alone. The modules that it uses are PA/68 texts and
are read as such.

### Texts for GNU Algol 68

`--gnu` takes `NOTE ... ETON` comments, tags that end in an underscore, a case clause with a single unit in its in part,
and `NIL` as a statement, among others.

`b SET n`, `b CLEAR n` and `b TEST n` are for bits of every size. Bit n is the n-th least significant, counted from 0;
`ELEM` counts from 1 at the most significant.

Outside 0 to `L bits width - 1`, `SET` and `CLEAR` yield b and `TEST` yields `FALSE`. No check reports it.

### The priorities of its operators

The operators that `--gnu` adds have a priority there without a declaration:

| Operators | Priority |
|---|---|
| `SET`, `CLEAR`, `TEST` | 7 |
| `ANDTH`, `ANDF`, `THEF` | 3, as `AND` |
| `OREL`, `ORF`, `ELSF` | 2, as `OR` |

A priority that the program declares wins. Without `--gnu` these are words like any other: an operator with two operands
needs its `PRIO`, or its use is `E-SYN-30`.

That holds too where `--standard` gives the GNU compatibility prelude and `--gnu` is absent.

`ANDTH`, `OREL` and the four others elaborate both operands. In GNU Algol 68, `ANDTH` and `OREL` elaborate the second only
where the first leaves the answer open, and every operator binds more tightly than they do.

### The Report's own language

With `--report`, a program may declare `PURE`, `MODULE` or `VEC` as modes or operators, as any program of the Report
may. The extensions and the modules are then not there to be used.

It may stand beside `--gnu` and `--supper`. The compiler notes the profile at the head of its text.

`PR profile ... PR` in a program has no effect but the warning `W-pragmat`: the command line decides.

### Point stropping

With `--point`, a tag may be written in capital or small letters, so `Count` is `count`. It is refused together with
`--supper`.

### In a session

A session of `pa68i` reads its inputs as modules. So it refuses `--report` and `--point`, unless it is given a file to
run.

### Sizes

A size that PA/68 does not have is `E-SYN-61`, and the message names the sizes.

With `--fold-sizes` it is one mode with the longest or the shortest size, in every text that the tool reads, a session's
inputs too.

### What the lexer alone takes

`--extended` and `--no-modules` of `pa68lex` say which words it reserves.

## What is written

### The compiler's text

`-o FILE` names it, and `pa68c` must have it. The [wrappers](options/programs.md#making-a-program) can do without.

The text is C, or assembler text where `--native` is given or the name ends in `.s`.

### For a debugger

`-g` describes the program to a debugger. Native text gets the routines, variables and modes, and
[Debugging a native program](native/debugging.md#debugging-a-native-program) says what `gdb` shows.

C text gets `#line` directives, which name the lines of the source. `pa68nc` and `pa68cc` hand the switch on.

### Another machine

`--target=TRIPLE` names it:

| Target | What is written |
|---|---|
| `x86_64-linux-gnu` | either text; the default |
| `wasm32-wasip1` | C only, for [a web browser](web.md) |

### Dumps

The tools that dump write to the standard output. `--count` writes a line of counts instead.

`pa68ir` has more forms:

| Give | What it writes |
|---|---|
| `--all` | the routines of the preludes too |
| `--source` | every line of the program before what was made of it |
| `--vec-sites` | what is known of each vector generator |
| `--vec-bodies` | which loops a device can run, and why another cannot |
| `--vec-texts` | the same, with the texts for the devices: OpenCL C and PTX |

The answer of `--vec-bodies` depends on the checks, so `pa68ir` takes `--check` for it. With `--module`, `--vec-sites`
answers for a module compiled by itself.

### The listing

`--ir-listing=FILE` writes what the compiler has made of every source line into FILE, beside its text. `pa68nc` and
`pa68cc` hand it on.

FILE must not be that of `-o`. A program that is refused gets no listing.

[The listing](ir/listing.md#the-listing) says how to read it.

## The checks

`--check=LIST` switches checks on, or off with `no-` before the name. The list is read from left to right, so
`--check=none,overflow` is that check alone.

A list that is empty, or has a comma without a name beside it, is refused as an unknown name is.

| Check | What a program that fails it ends with |
|---|---|
| `bounds` | `F-bounds`: a subscript or trim outside its row, an assignation of a row with other bounds, a place outside the bits or bytes in `ELEM`, or a row too long for `bits pack` or `bytes pack` |
| `overflow` | `F-integral-overflow` |
| `real` | `F-division-by-zero` of real numbers, and the other failures of real arithmetic |
| `all`, `none` | every check of this table on, or off |

### Which are on

| Tool | Checks |
|---|---|
| `pa68c` and its wrappers | all but `overflow` |
| `pa68run`, `pa68i`, `pa68jrun` | all |

So a program whose integers overflow goes on under `pa68nrun` and fails under `pa68run`, unless both get the same list.

### Without a check

- Without `overflow`, integers wrap, and so does `SHORTEN` of an integer. That is their meaning in PA/68.
- Without `real`, infinities and NaNs go on as IEEE 754 says ([floating.md](floating.md)).
- Without `bounds`, a compiled program reads and writes where its subscript points. The reference interpreter always
  checks the bounds of rows.
- `ELEM`, `bits pack` and `bytes pack` then still have a value, the same on every engine, as the next table says.

| Without `bounds` | What it yields |
|---|---|
| `ELEM` of bits, outside 1 to `L bits width` | `FALSE` |
| `ELEM` of bytes, outside 1 to `L bytes width` | the null character |
| `L bits pack` of a longer row | the bits of its last `L bits width` truth values |
| `L bytes pack` of a longer text | the bytes of its first `L bytes width` characters |

`bits_pack (LONG 16r1)` packs such a longer row: `LONG BITS` have 128 truth values. With the check it is `F-bounds`; write
`SHORTEN LONG 16r1`.

### What is always checked

A dereferenced `NIL`, an integral division by zero, a scope that has ended, an undefined value and an assertion that
does not hold. They have no name in the list, and an unknown name is refused.

### In the program's text

`PR check LIST PR` does the same: [Pragmats](options/pragmats.md#checks).

## The optimiser and the processor

### Optimising

`--opt` runs the [optimiser](ir/optimiser.md) before any engine sees the program. There are no levels, and without it
nothing is optimised.

`--explain-opt` does the same, and writes to the standard error what was done to which routine.

### The processor

`--cpu=NAME` says which instructions native code may use, and how loops are packed.

| Name | Instructions |
|---|---|
| `generic` | those that the installation was built for; the default |
| `x86-64` | those that every such processor has |
| `x86-64-v3` | with AVX2 |
| `x86-64-v4`, `generic-v4` | with AVX-512, in vectors of 256 bits |
| `zen5` | with AVX-512, in vectors of 512 bits |

A program for more than the installation was built for tests the processor at its start. Where it lacks something, the
program ends with status 70.

### Tuning

`--tune=ITEM,...` changes single facts. It may be given several times, and later items win.

| Item | What it sets | Default |
|---|---|---|
| `inline-budget=N` | the longest routine, in instructions, that is put in the place of its call; 0 for none | 40 |
| `inline-depth=N` | how many levels of calls inside such a routine are treated the same way | 3 |
| `inline-growth=N` | how many instructions the copies of one routine may add; the [optimiser](ir/optimiser.md) says what is exempt | 1000 |
| `loop-align=N` | the alignment of loops in bytes; 0 for none | 16 |
| `prefetch=HINT` | hints to fetch rows ahead: `prefetcht0`, `prefetcht1`, `prefetcht2` or `prefetchnta` | none |
| `prefetch` | the same as `prefetch=prefetcht0` | |
| `no-prefetch` | no hints | |
| `distance=N` | how many bytes ahead a hint points | 128 |
| `latency=N` | how many cycles a hint has to hide | 300 |
| `pack-from=N` | from how many turns on a loop is packed | what one vector holds; 4 with vectors of 512 bits |

An unknown or empty processor or item, or a number that is none, is refused with status 2.

### Measured settings

`pa68tune` measures the items on your machine, and writes them to `cpu.tune` beside the tools. `pa68nc` and `pa68cc`
read that file before their own switches, so a switch wins.

Remove the file to go back to the defaults.

## Devices

`--vec=LIST` names devices, and `--vec-memory=AMOUNT` how much of their memory a program may use.

- The compiler notes both in the program. `PA68_VEC` and `PA68_VEC_MEMORY` override them when it runs.
- `pa68i --native` uses them for the session. `pa68run`, and `pa68i` without `--native`, read them and use no device.
- An empty LIST is `none`, as an empty `PA68_VEC` is: a script may give either from a variable.
- With any LIST but `none`, native code also offers parallel loops to the devices.

With the word `verify` in the list, the processor [checks what the devices compute](vec/verify.md).

[Devices](vec.md) has the lists and the amounts, and the tool `pa68devices`, which lists and measures the devices of a
machine.

## The status a tool ends with

| Status | Meaning |
|---|---|
| 0 | done; a program that ran has ended |
| 1 | the program failed: a line `error F-...` on the standard error says where and why |
| 1 | from `pa68restyle --check`: a text is not in the house style |
| 1 | from `pa68nc` or `pa68cc`: the program is compiled and [cannot be linked](options/programs.md#what-is-refused) |
| 2 | the command line is wrong, a file cannot be read, or a text cannot be written |
| 3 | the text is refused: lines `error E-...` |
| 70 | a fault or a limit of the implementation (`F-implementation`, `E-IR-1`), or a processor that is too old |
| 71 | the program ran out of stack or memory, asked for a row that no memory can hold, or lost a device with values (`F-resource-exhaustion`) |
| 72 | every task of the program waits, and nothing can wake one (`F-deadlock`) |
| 128 and a signal's number, as a shell shows it | the signal ended the program: a C function that it called has failed (`E-RT-2`), or somebody sent it. 139 is a segmentation fault, 134 an abort |

The tools that dump a pass and the neutralizer use them too.

A program that runs under `--gnu` may choose its own status: `posix_exit (7)` ends it with 7.

A warning (`warning W-...`) changes no status. [diagnostics.md](diagnostics.md) explains every code.

## When a file cannot be written

### The text of a tool

A tool says `cannot write FILE` and ends with 2: the device is full, or a limit of the system stops the file. The
wrappers end the same way, and assemble, compile and run nothing.

### The standard output

The compiler, and the tools that show a pass or treat source texts, say `cannot write the standard output` and end with
2.

The wrappers, `pa68tune` and `pa68devices` do not look at it: their `--help` on a full device does not end with 2.

The interpreter and the session of an installation end as any PA/68 program does, with `F-transput` and status 1
([transput.md](transput.md)).

### Sources that `pa68restyle` rewrites

A source is written whole or not at all. The new text goes into `FILE.pa68new` first, then into the source itself, which
keeps its permissions and links.

| What fails | What is left |
|---|---|
| the text beside the source cannot be written | the source as it was |
| the source itself cannot be written | the new text in `FILE.pa68new`, which the message names |
| `FILE.pa68new` is there already | both files as they were |

Each ends with status 2.

## Examples

Each line of this block runs as it stands, from the directory of the repository with the build beside it:

```sh fragment
echo 'BEGIN print (("Hello, world", newline)) END' > hello.a68
../build/stage0/pa68c --version
../build/stage0/pa68c --help
../build/stage0/pa68nc --help
../build/stage0/pa68c hello.a68 -o hello.c
../build/stage0/pa68c --opt --cpu=zen5 --tune=inline-budget=60,loop-align=32 hello.a68 -o hello.s
../build/stage0/pa68nc --opt --check=all hello.a68 -o hello && ./hello
../build/stage0/pa68nc --explain-opt hello.a68 -o hello 2> account.txt
../build/stage0/pa68cc --check=no-bounds,overflow hello.a68 -o hello_c && ./hello_c
../build/stage0/pa68run --check=no-overflow hello.a68 first second
../build/stage0/pa68nrun --opt hello.a68
../build/stage0/pa68jrun hello.a68
../build/stage0/pa68ir --opt --count hello.a68
../build/stage0/pa68c --opt --ir-listing=hello.lst hello.a68 -o hello.s
../build/stage0/pa68nc --ir-listing=hello.lst hello.a68 -o hello && grep -c '^hello.a68:1 ' hello.lst
../build/stage0/pa68cc --ir-listing=hello_c.lst hello.a68 -o hello_c && cmp hello.lst hello_c.lst
../build/stage0/pa68ir --source --opt hello.a68
PA68_WORKERS=4 PA68_GC=verbose ./hello
```

## How this is checked

`make check-options` compares the tables of this document with those of the tools, both ways, and asks every tool how it
reads a command line.
