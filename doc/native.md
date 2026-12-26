# The native backend

The native backend writes x86-64 assembler text from the IR. The assembler and the linker make the program, and no C
compiler is needed.

This document is for whoever works on the backend, on the runtime below it, or on the collector.

## Where to look

### How the text is made

| Subject | Document |
|---|---|
| the runtime without a C compiler, values, calls, checks, debugging, targets | [the emitter](native/emitter.md) |
| variables and modes in `gdb` | [Debugging a native program](native/debugging.md) |
| symbols, modules compiled for linking, position-independent code | [objects](native/objects.md) |
| maps, and reals in registers | [loops and reals](native/loops.md) |

### What a program pays

| Subject | Section |
|---|---|
| routines without a body | [The routines a program needs](native/frames.md#the-routines-a-program-needs) |
| before the first unit runs | [What a start costs](native/frames.md#what-a-start-costs) |
| the entry of a routine | [What a prologue clears](native/frames.md#what-a-prologue-clears) |
| places in a frame | [One place for what is never needed at once](native/frames.md#one-place-for-what-is-never-needed-at-once) |
| an application that may come too early | [What a jump over a declaration costs](native/frames.md#what-a-jump-over-a-declaration-costs) |
| packed turns | [Packed loops](native/loops.md#packed-loops) |
| real variables in registers | [REAL homes](native/loops.md#real-homes) |
| whole numbers of reals | [ENTIER and ROUND in place](native/processor.md#entier-and-round-in-place) |
| the interpreter that an installation has | [What a frame costs](native/interpreter.md#what-a-frame-costs) |

### Stacks

| Subject | Section |
|---|---|
| the two pragmats | [The stacks a program asks for](native/stacks.md#the-stacks-a-program-asks-for) |
| large frames | [A frame larger than the margin](native/stacks.md#a-frame-larger-than-the-margin) |
| the end of a stack | [Where a stack ends](native/stacks.md#where-a-stack-ends) |

### Storage

| Subject | Section |
|---|---|
| when it runs, what it reads, its modes for tests | [the collector](native/collector.md) |
| who may allocate | [The threads of the collector](native/collector.md#the-threads-of-the-collector) |
| arenas, granules, pages | [Where the heap's memory comes from](native/heap.md#where-the-heaps-memory-comes-from) |
| storage on devices | [The collector's domains](native/domains.md#the-collectors-domains) |
| what a `VEC` generator tells the runtime | [Vector generators and the table of sites](native/domains.md#vector-generators-and-the-table-of-sites) |

### The processor and the pool

| Subject | Section |
|---|---|
| `PA68_MARCH`, and the check at the start | [The processor level of a build](native/processor.md#the-processor-level-of-a-build) |
| chains of tasks | [the pool's questions about tasks](native/tasks.md) |

## The parts

| Part | Where |
|---|---|
| the emitter | `src/backend/amdsysv.a68`, `amdmaps.a68` |
| targets and processors | `src/backend/targets.a68` |
| the choice of the emitter | `src/backend/native.a68` |
| the runtime's exported helpers | `rt/c/pa68entry.c`, generated |
| helpers for this backend alone | `rt/c/pa68native.c` |
| the program unit | `rt/c/pa68main.c` |
| the pool | `rt/c/pa68par.c`, `pa68tasks.h` |
| the collector and the system layer | `rt/sys/src/gc.rs`, `lib.rs` |

## How to use it

```sh fragment
pa68c --native -o prog.s prog.a68     # the text alone
pa68nc prog.a68 -o prog               # an executable
pa68nrun prog.a68                     # compile and run
```

The text has a comment for every routine and every operation of the IR. So it can be read beside the output of `pa68ir`.

## How a change is checked

### The programs

`make check-native-run` runs the run tests natively, and `make check-native-corpus` the corpora.

### Against the C path

`make check-diff-native` compares both compiled engines over the corpora. `make check-diff-engines` compares all
engines. `tests/tools/diff-check.py` does it, and `tests/c/diff-allow.txt` names the programs that may differ.

A program that prints its own name differs by it.

### The compiler as a program

`make stage1` builds the compiler with itself, natively. `make check-fixpoint` compares the texts that it writes with
those of the stage before.

The programs of that stage are optimised. `make PA68_OPT= stage1` builds them without `--opt`.

The compiler does not use everything that the emitter can do. So `make check-fp-stage1` also runs tests on the
interpreter that the native backend has compiled.

### What no output shows

Costs, frames and forms of the text have checks of their own. Every document names them at its end.
