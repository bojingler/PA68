# Environment variables

What the environment tells the tools, and a program that runs.

## For the tools

| Variable | What it does |
|---|---|
| `PA68_LIB` | directories in which modules are looked for, separated by colons, behind those of `-I` and `-L` |
| `PA68_CALL_DEPTH=N` | the [depth of calls](#the-depth-of-calls) of the reference interpreter |
| `PA68_STACK_KB=N` | the stack that a tool asks for when it starts, 8 GiB of addresses unless set |

`PA68_STACK_KB` is about the tool itself, and the wrappers use it for the compiler they start. It says nothing about the
program.

### For those who debug the tools

| Variable | What it does |
|---|---|
| `PA68_TOOL_WRAP` | a program through which the wrappers start the compiler |
| `PA68_LINK_CC` | the C compiler that links |
| `PA68_LINK_MARK` | when set, `pa68link` marks every line that it writes |

## For a program that runs

A compiled program reads them, and so does `pa68i --native`.

| Variable | What it does |
|---|---|
| `PA68_WORKERS=N` | how many workers the parallel constructs have, 1 unless set |
| `PA68_MAIN_STACK=SIZE`, `PA68_TASK_STACK=SIZE` | [stacks](#stacks) |
| `PA68_OUT_LINES=1` | every finished line of output is written at once ([transput.md](../transput.md)) |
| `PA68_GC=WORD,...` | [the collector](#the-collector) |

### Stacks

SIZE is that of [the pragmats](pragmats.md#the-size). The variables win over the pragmats, and are taken as they stand.
A wrong size ends the program at its start, with status 2.

`PA68_TASK_STACK` is given to every worker. Where one cannot be made, the program fails with `F-resource-exhaustion`.

### The collector

| Word | What it does |
|---|---|
| `verbose` | reports at the end |
| `off` | never collects |
| `growth=N` | how many times the live storage may be allocated between two collections, 2 unless set |
| `sites` | reports which kinds of blocks were allocated |

`stress`, `poison` and `resident` are [for tests](../native/collector.md#modes-for-tests).

### Devices

| Variable | What it does |
|---|---|
| `PA68_VEC=LIST` | the devices, in place of the program's `--vec` |
| `PA68_VEC_MEMORY=AMOUNT` | the memory on them, in place of `--vec-memory` |
| `PA68_VEC_VERBOSE=1`, `2` | a report at the end; with 2 also every decision about where storage lies |
| `PA68_VEC_LOG=FILE` | where the decisions are written, the standard error unless set |
| `PA68_VEC_TUNE=ITEM=VALUE,...` | [settings](../vec.md#pa68_vec_tune) |
| `PA68_VEC_CACHE=off` | no file of facts is read or written |
| `PA68_VEC_SITES=off` | nothing the compiler found out about the generators is used, nor are blocks counted by generator |
| `PA68_DEVICES=PATH` | the tool that verifies devices; the run wrappers name the one beside them |
| `PA68_HOST_QUIET=NUMBER` | how many processors other programs may keep busy while the host is measured for [its record](../vec.md#the-processor-on-a-busy-machine) |

`PA68_VEC_VERBOSE=1` also reports the calls of [the vector kernels](../libraries/inside.md).

## The depth of calls

The reference interpreter counts how deep calls lie in each other. A task starts at the depth of what created it.

### Beyond it

A call beyond the depth fails with `F-resource-exhaustion` and status 71, as a compiled program does at the end of its
stack.

The message names the stack of a parallel constituent where the call lies in one, or in a task that one has made.

### How deep it is

100 000 calls, or what `PA68_CALL_DEPTH` says. It is more where a large main stack is asked for, by `PA68_MAIN_STACK` or
by a pragmat: then a call for every 48 bytes of it. It is never less.

A session takes its depth when it starts.

### What a call takes

A call with large local rows takes much more storage than a plain one. Such a recursion may need very much of it before
it reaches the depth.

## For tests

`PA68_ISA=LEVEL` lets the runtime believe that the processor is an older one: `sse2`, `sse4`, `avx2` or `avx512`. It
never raises the level.

A program or a tool that needs more than that ends at its start with status 70, as on such a processor
([The processor level of a build](../native/processor.md#the-processor-level-of-a-build)).

Variables that force or report one mechanism, such as `PA68_POOL_VERBOSE` and `PA68_CHUNK_NS`, are named where that
mechanism is described: [the pool's](../cabi/pool.md#variables-for-tests) and in [native.md](../native.md).

## For those who build PA/68

| Variable of the Makefile | Where |
|---|---|
| `O`, `PREREQ` | `README.md` |
| `PA68_MARCH` | [The processor level of a build](../native/processor.md#the-processor-level-of-a-build) |
| `PA68_OPT` | [The compiler as a program](../native.md#the-compiler-as-a-program) |
| `PA68_TARGET` | [Targets](../native/emitter.md#targets) |
| the limits of the checks | [The rules of the checks](../validation/rules.md) |
