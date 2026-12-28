# Validation

PA/68 is checked by running programs on everything that can run them, and comparing (Foundation 10.7). Every program
must behave the same everywhere, byte for byte.

## Where to look

| You want to know | Document |
|---|---|
| which target checks what | this one |
| what a check must keep to, and what ends a program that runs away | [How the checks themselves behave](validation/rules.md#how-the-checks-themselves-behave) |
| how what no output shows is checked: costs, storage, stacks | [What no output shows](validation/properties.md), with [What a compilation asks of the system](validation/properties.md#what-a-compilation-asks-of-the-system) |
| how programs are generated | [Generated programs](validation/generated.md), with [Generated programs with modules](validation/generated.md#generated-programs-with-modules) |
| what the engines are compared with | [Oracles and corpora](validation/oracles.md) |

`CONTRIBUTING.md` says what a change must pass.

## What is compared

### The engines

| Engine | Runner |
|---|---|
| E1, the reference interpreter | `pa68run` |
| E2, the C backend | `pa68crun` |
| E3, the native backend | `pa68nrun` |
| E4, the interactive engine | `pa68jrun`, `pa68i` |

They run with and without the optimiser, with one and with many workers, and under different sets of checks.

### What decides

- A *golden* is an expected output in the repository. It decides where there is one.
- A *differential* compares engines with each other, or with another implementation.
- A *model* works out what a program must do, apart from every engine. It is needed where all engines share a decision,
  as for what the front end does.

### Where outputs may differ

Where the Report leaves alternatives (category 2 of Foundation 10.4). Such programs stand in a list and are compared
with their set of outcomes by hand.

## The whole check

`make check` runs all of these. `make print-checks` lists them, and `make check-one` and `make check-two` are its two
halves.

The recipe of a target in the `Makefile` names its tools, most of them in `tests/tools`. Each tool says at its head what
it holds.

### Programs on the engines

| Target | What it holds |
|---|---|
| `check-run`, `check-c`, `check-native-run`, `check-jit` | each engine over the project's programs, and most over the corpora |
| `check-repl` | the transcripts of sessions on both session engines |
| `check-interp-c` | the reference interpreter compiled through C, a large program of that path, on the project's programs; `check-c` runs it too |
| `check-shipped` | the interpreter and the interactive engine that an installation ships |
| `check-web` | the reference interpreter built for [a web browser](web.md), under Node; "not tried" where its toolchain is missing |
| `check-examples` | the examples of [the browser's page](web/page.md#the-examples) on the engines of the command line, without and with the optimiser |
| `check-webpage` | that page as its package holds it ([Its check](web/page.md#its-check)); "not tried" where the toolchain is missing |
| `check-fp` | the bits of real arithmetic, functions and conversions ([Reals inside](floating/inside.md#what-each-check-holds)) |
| `check-opt` | the optimiser: its dumps, and programs, modules and library with it |
| `check-lib` | the library, and programs with modules |
| `check-mcts` | the MC ALGOL 68 Test Set, where the machine has the file |

### The front end

| Target | What it holds |
|---|---|
| `check-lex`, `check-syntax`, `check-modes`, `check-ident`, `check-coerce`, `check-scope`, `check-effects`, `check-ir` | the result of each pass, on goldens and corpora |
| `check-operators` | every operator, constant and function of the Report's standard prelude: modes, yields, priorities, at every size |
| `check-boot` | the neutralizer |
| `check-self` | the compiler's own sources, and that none applies an identifier before its declaration (`tests/tools/forward-use.py`) |
| `check-purity` | the classification of the prelude's routines |

### Native code, C text and the processor

| Target | What it holds |
|---|---|
| `check-native` | the runtime by unit tests in C (`tests/native`), and the objects it is made of |
| `check-level` | that a build has only instructions of its level, and that the start check refuses an older processor |
| `check-baseline` | builds for the lower levels |
| `check-simd` | the runtime's vector kernels against plain loops |
| `check-maps` | which loops become packed ones, with which instructions, and what they gain |
| `check-dwarf` | the lines and frames that a debugger reads |
| `check-debug` | what `gdb` shows of the variables of a program compiled with `-g` |
| `check-start` | what the start of a program does |

### Storage, tasks and transput

| Target | What it holds |
|---|---|
| `check-gc` | the collector under stress |
| `check-par` | parallel clauses, by generated programs |
| `check-writes` | when a program writes, seen from outside |
| `check-limits` | what happens when storage or a stack runs out, what the tools ask of the system, and how their work grows |

### Modules, C and devices

| Target | What it holds |
|---|---|
| `check-modgen`, `check-modlife` | the module facility, against models |
| `check-qualify` | what stands where a `PURE PROC` is required, against a model |
| `check-sep` | separate compilation: hand tests, and programs compiled against interfaces and against sources |
| `check-ffi` | calls of C, by hand tests and generated ones |
| `check-vec`, `check-coexec` | `VEC` storage, whole-row operations and loops on simulated devices and on stand-ins for the drivers (`doc/vec/checks.md`) |
| `check-beside` | what lies behind a long iteration of a `DPAR FOR` is begun by others meanwhile, and what a short loop pays for it |
| `check-vecfuzz` | generated programs whose loops run on simulated devices and on stand-ins for the drivers |
| `check-cuda-tools` | the PTX of the runtime and of the tests' bodies with the CUDA Toolkit, where it is installed |

### Generated programs

`check-fuzz` and `check-vecfuzz` run fixed sets. [Generated programs](validation/generated.md) has the rest.

### Tools and documents

| Target | What it holds |
|---|---|
| `check-options` | `doc/options.md` against the tools' own tables, both ways, and how every tool reads a command line |
| `check-codes` | `doc/diagnostics.md` against the sources and the goldens, both ways |
| `check-library` | the names that the library's modules publicize, and their modes, against `tests/library.frozen` |
| `check-docs` | the rules for the documents of `doc/` and `spec/`, and their examples |
| `check-testlists` | the Foundation's test lists against the tests |
| `check-skill` | the examples and claims of `skills/pa68` |
| `check-install` | an installation that was moved, on the README's first program |
| `check-style`, `check-version`, `check-prelude`, `check-generated`, `check-dispatch` | the house style, the version's number, generated files that are current, and complete dispatch tables |

## Beyond the whole check

| Target | What it holds |
|---|---|
| `check-fixpoint` | the compiler that PA/68 built natively writes the same C texts, native texts and IR dumps as the one of the bootstrap stage; two compilations that fail alike are no equality |
| `check-fixpoint-c` | the same for the compiler built through C |
| `check-fp-stage1` | the reals again on the interpreter that PA/68 built, and the bounds on its frames |
| `check-native-corpus`, `check-jit-corpus` | one engine over the corpora and the project's programs, against what each program expects |
| `check-diff-engines` | the three engines against each other on the same programs |
| `check-diff-native` | the two compiled engines against each other, without and with the overflow check |
| `check-opt-corpus` | the three engines against each other, without and with the optimiser |
| `check-workers` | parallel programs with few and with very many workers, and under the collector's stress mode |
| `check-math` | the elementary functions against MPFR |
| `check-septime` | that separately compiled programs are as fast as whole ones |
| `check-vec-device` | the devices of this machine |
| `check-vec-sweep` | the tests of loops on devices again, with loops that look cheap and with loops that look dear |
| `check-vec-kth` | loops on two devices of which one call of a driver goes wrong, each call in turn |
| `fuzz-vec-device` | generated programs on the devices of this machine, on demand only |
| `fuzz`, `fuzz-debug`, `fuzz-ffi`, `fuzz-mod`, `fuzz-modlife`, `fuzz-par`, `fuzz-publics`, `fuzz-qualify`, `fuzz-trims` | generated programs, with `SEED=n COUNT=n` |

## Two checks in more detail

### Separate compilation: `check-sep`

- The programs of `tests/sep`: packets, interfaces, the links of objects, what the wrappers refuse, the scopes of what a
  module hands on.
- Every program is compiled against the interfaces and against the sources. Diagnostics and the optimiser's account must
  agree (`tests/tools/interface-check.py`).
- Generated programs whose modules publicize routines, and values that hold routines, are compiled whole and apart. Both
  are compared with [a model](validation/generated.md#what-modules-publicize).

### Its speed: `check-septime`

The programs of `tests/septime` are linked at many placements of their code, and both forms run in turns on one
processor. So a difference is not one of placement (`tests/tools/septime-check.py`).

It is a step of the nightly matrix.

## The litmus programs

The programs of Foundation 4.4.6 (L1 to L4) are `tests/run/par_l*.a68`, with the specification's outcomes as goldens.

## The nightly matrix

### What it runs

`make nightly` (`tests/tools/matrix.py`) runs everything above in one go: the targets of `make check`, those beyond it,
the builds for the lower levels with their whole checks, and generated programs with seeds from the date.

### What it leaves

| Place in the build directory | Content |
|---|---|
| `nightly/DATE.md`, `nightly/latest.md` | a table of the steps, the versions, and the end of every failing log |
| `nightly/DATE/STEP.log` | the output of a step |
| `nightly/DATE/fuzz-PROFILE/` | generated programs on which engines disagree |

### Choosing

| Switch | Effect |
|---|---|
| `--only`, `--skip` | which steps run |
| `--count`, `--seed` | how many generated programs, and which |
| `--timeout` | the limit of a step; at its end the step's whole process group is ended |

`tools/nightly.sh` is the wrapper for cron. It keeps the last thirty reports. The repository schedules nothing.
