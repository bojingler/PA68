# Making and running programs

The engines and the wrappers: what each does with a program, which files it leaves, and how separate objects are linked.
The switches are in [options.md](../options.md).

## Running a program

| Command | What it does |
|---|---|
| `pa68nrun [switches] FILE [argument]...` | compiles natively and runs the program |
| `pa68crun [switches] FILE [argument]...` | compiles through C and runs the program |
| `pa68jrun [switches] FILE [argument]...` | compiles in memory and runs the program: `pa68i --native` on a file |
| `pa68run [switches] FILE [argument]...` | interprets the program |
| `pa68i [switches] FILE [argument]...` | the same in the interactive engine |

What stands behind the file goes to the program, whatever it looks like.

The status is the program's. It is 3 where the program is refused, and 2 where the command line is wrong
([every status](../options.md#the-status-a-tool-ends-with)).

### Files that `pa68nrun` and `pa68crun` make

They lie in `TMPDIR`, or else in `/tmp`, and are removed when the program has ended.

So these two refuse `-o`. They refuse `-lNAME` as well: a program names its libraries in
[link pragmats](pragmats.md#foreign-libraries).

### Following a program

`pa68run --trace` writes a line for every instruction to the standard error. The standard prelude comes first, so there
are very many lines before those of the program.

## A session

`pa68i [switches]` without a file reads inputs from the standard input. It interprets them, or with `--native` compiles
them.

`--prompt=TEXT` and `--more=TEXT` set the prompts of an input and of its further lines.

[Sessions](../repl.md) has everything else.

## Making a program

| Command | What it does | What it leaves beside the program |
|---|---|---|
| `pa68nc [switches] FILE [OBJECT]... -o PROGRAM` | compiles natively, assembles, links | `PROGRAM.s`, `PROGRAM.o` |
| `pa68cc [switches] FILE [OBJECT]... -o PROGRAM` | compiles to C, has the C compiler compile that, links | `PROGRAM.c`, `PROGRAM.o` |

Without `-o` the program is `a.out`.

### What the wrappers read themselves

| Switch | What it does |
|---|---|
| `-o PROGRAM` | names the program, or with `-c` the object |
| `-c` | compiles a module by itself |
| `-L DIR` | a directory for the linker, and for modules |
| `-lNAME` | a library for the linker |
| `*.o` | an object to link |

They give everything else to the compiler. `pa68nc` reads `--target=` as well, for the assembler and the linker.

### Where a wrapper finds its parts

The compiler lies beside its own file, and the runtime at a place relative to it. So an installation or a build
directory may be moved or copied.

## Modules compiled separately

[Modules compiled by themselves](../modules.md#modules-compiled-by-themselves) has an example.

### Compiling

```sh fragment
pa68nc -c scale.a68 -o scale.o
```

This makes the object `scale.o` and the interface of the module, `NAME.pa68i` with the module's name in small letters.

### Linking

```sh fragment
pa68nc prog.a68 -o prog              # the objects that the interfaces name
pa68nc prog.a68 scale.o -o prog      # and those given
pa68nc prog.o scale.o -o prog        # the link alone, with a new object
```

An object is linked once, however often it is named. The link alone finds the libraries of the link pragmats in the
objects.

### Sources and objects apart

An interface is taken before a source, wherever each lies. So sources in `src` and objects in `obj` work with `-I obj`.

### What is refused

Each is one line on the standard error.

| What is wrong | Status |
|---|---|
| objects of modules, and none of a program | 2 |
| the objects of two programs | 2 |
| an object of the other wrapper: `pa68cc`'s given to `pa68nc` | 2 |
| an object given that is not there | 2 |
| `-c` with an output that is no object | 2 |
| an object or an interface where a program's text is wanted | 2 |
| a library of a link pragmat that is not found; the engines that run a program end with 3 | 1 |
| a module's object that is named and is not there, or is not given (`E-MOD-2`) | 1 |
| an object compiled against another interface than the one there is (`E-MOD-9`) | 1 |
| the object of a module that the program does not use (`E-MOD-9`) | 1 |

## Measuring the machine

`pa68tune` measures the [tuning items](../options.md#tuning) in.

| Switch | What it does |
|---|---|
| `--cpu NAME` | begins from this processor |
| `--repeat N` | how often each program runs |
| `--workloads DIR` | the programs to run |
| `--program FILE` | one program of your own |
| `--args ARGS`, `--build-flags FLAGS` | what that program is run and compiled with |
| `--dry` | reports, and writes no `cpu.tune` |

## How this is checked

`make check-options` runs the wrappers with what they take and refuse. `make check-sep` links separate objects.
