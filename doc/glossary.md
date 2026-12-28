# Glossary

What a word means in these documents, in the messages of the tools, in the commit messages and in the roadmap.

The Revised Report's own terms (mode, coercion, environ, range, scope, serial clause, unit) keep the Report's meaning
everywhere. They stand here only where PA/68 adds something to them.

## Where to look

| Words about | Section |
|---|---|
| the Report, the Foundation, the companions | [The documents](#the-documents) |
| extensions, bodies, tasks, failures, modules, C, transput, devices | [The language](#the-language) |
| engines, sessions, wrappers | [Engines and tools](#engines-and-tools) |
| stages, the inside of the compiler and of the runtime | [The implementation](#the-implementation) |
| goldens, oracles, generated programs | [Checks](#checks) |
| slices, decisions, release stages | [The project's names](#the-projects-names) |

## The documents

| Word | What it is |
|---|---|
| **the Report**, RR | the Revised Report on the Algorithmic Language ALGOL 68. "RR 5.4.4.2" is a section of it; a source often names the spread of the scanned pages too |
| **the Foundation** | the Foundation Specification, `spec/foundation_specification.md`, the normative basis: the Report implemented faithfully, the meaning of parallelism, and the extensions. "Foundation 5.11.1" is a section of it |
| **amendment** | a numbered change of the Foundation. Its text is changed in no other way |
| **companion** | a chapter beside the Foundation, named by a letter |
| **manifest** | `spec/manifest.md`: every choice that the Report leaves to an implementation, as PA/68 makes it |
| **conformance statement** | `spec/conformance.md`: what of the Foundation is built, construct by construct |

### The companions

| Letter | Document |
|---|---|
| A | the assessments, `spec/assessments.md` |
| C | the conformance statement, `spec/conformance.md` |
| F | the foreign interface, `spec/foreign_interface.md` |
| M | modules, `spec/modules.md` |
| V | `VEC`, `spec/vec.md` |

## The language

### Extensions and profiles

| Word | What it is |
|---|---|
| **the extensions** | `DPAR`, `DPAR FOR`, `ASYNC` with `FUT` and `AWAIT`, `SNAPSHOT`, `PURE PROC` and `PURE OP`, and the generator `VEC` (Foundation 5; Companion V) |
| **extended profile** | the language with the extensions, whose bold words are reserved |
| **Report profile** | what `--report` selects: a program may use those words as modes or operators (Foundation 0.3) |

### Bodies

| Word | What it is |
|---|---|
| **deterministic body** | a unit of a `DPAR`, the body of a `DPAR FOR`, or the enclosed clause of an `ASYNC` (Foundation 5.3, 5.8). Calls in it must be pure |
| **capture** | what a body applies from outside. A captured variable is taken as its value |
| **shareable mode** | a mode whose values may cross into a deterministic body, or out of it (Foundation 5.3) |
| **pure routine text** | a routine text under `PURE` |
| **frozen environment** | what the routine of a pure text keeps where the text is used as a value: the values it applies, as they were |

### Tasks

| Word | What it is |
|---|---|
| **future** | a value of a mode `FUT M`, made by `ASYNC` and read by `AWAIT` |
| **parallel clause** | the Report's `PAR` clause. Its units are the **constituents**: [fibers of the main thread](cabi/tasks.md#parallel-clauses), which take turns only where one waits |
| **task** | the user task, which is the program itself, a constituent, or a body |
| **task path** | the constructs and child indices that name a task (Foundation 8.8). A failure of a run names it |

### Scopes and failures

| Word | What it is |
|---|---|
| **necessary environ** | the environ that a routine needs (RR 5.4.1.2, 3.2.2). It decides the routine's scope, and a value used beyond its scope is `F-scope` |
| **bracket** | an environ during a run: the place where it is entered, and the place where it is left |
| **failure outcome** | what a failure of a run is: its class (`F-scope`, `F-bounds`), its position of origin and the path of its task |
| **equivalent** outcomes | those in which these three are the same. The engines must give equivalent ones (Foundation 5.11.1) |
| **applied before its declaration** | an application elaborated before the declaration it applies: the warning `W-before` where the compiler sees it, and the failure `F-undefined-value` everywhere |

### Modules

| Word | What it is |
|---|---|
| **module** | a module definition, after Lindsey and Boom (Companion M). Its two parts are the **prelude** and the **postlude** |
| **access clause** | `ACCESS M ...`. It **invokes** the module and **reveals** what the module publicizes |
| to **publicize** | to declare with `PUB` |
| to **revoke** | to end what an access clause began. The postlude runs then |
| **`fin`** | the label that revokes the modules and ends the program |
| **`stop`** | the label that ends the program. It revokes the modules only under `PR stop: revoke PR` |
| **static**, **on the stack** | a module that is elaborated once, or once for [each invocation](ir/modules.md) |

### The standard environment

| Word | What it is |
|---|---|
| **standard environment** | the units that define the modules `STANDARD`, `GA68` and `JIT`. `--standard` gives others than the installation's |
| **standard prelude** | `rt/prelude/standard.a68`, which `make prelude` writes |
| **GNU compatibility prelude** | `rt/prelude/ga68compat.a68`, which comes with `--gnu` |

### Calls of C

| Word | What it is |
|---|---|
| **formal hole** | `NEST C "symbol"`: a C function, or with `&` a C object, as the value of an identifier |
| **`PURE C`**, **`BLOCKING C`** | marks of a hole: the function has no effects; a call of it may wait |
| **link pragmat** | `PR link "name" PR`, which names a library |
| **callback** | a `FOREIGN` value: a routine that C can call |
| **durable callback** | one that lives until it is released (Companion F) |

### Transput

| Word | What it is |
|---|---|
| **transput** | the Report's input and output (RR 10.3) |
| **book** | what is read or written: a stream, a book in memory, or a named book. A **file** reaches it through a **channel** |
| **view** | what a `FILE` holds: its own settings, over [a record that its copies share](transput/inside.md#files-views-and-records) |
| **event routine** | a routine called at an event, such as `on line end` or `on value error` |
| to **mend** | what an event routine that yields `TRUE` must have done to the condition, or the program fails with `F-event-not-mended`; [some events](transput/events.md#events-that-true-settles) are settled by `TRUE` alone |
| **logical end**, **physical end** | where the text written ends; where the book ends |
| **compressible** book | one whose lines a newline may shorten (RR 10.3.1.6) |

### Devices

| Word | What it is |
|---|---|
| **`VEC`** | the third generator, beside `LOC` and `HEAP`. Its rows may lie in memory that is shared with a device |
| **device** | an OpenCL or CUDA device, or a [simulated one](vec/simulated.md) |
| **granule** | the unit in which the [scheduler](vec/scheduler.md) places shared memory |
| **co-execution** | [one computation divided](vec/offer.md#co-execution) between a device and the host |
| **divided loop** | a loop of which [several devices](vec/bodies.md#a-loop-divided) compute a part each |
| **mark** | how a device names an iteration that it [would not give](vec/bodies.md#the-marks). The host computes it |
| **budget** | the memory of a device that a program [may use](vec.md#budgets) |
| **facts**, **record** | what was [verified and measured](vec.md#the-facts-of-a-device) of a device or of the host, and the file that has it |
| **site** | a `VEC` generator, by [what the program does](native/domains.md#vector-generators-and-the-table-of-sites) with its storage |
| **stand-in** | a library that takes the place of a [driver's](vec/backends.md#drivers-for-the-tests) in the tests |

## Engines and tools

| Word | What it is |
|---|---|
| **engine** | one way to run a program. There are four, and they agree on every test |
| **E1** | the reference interpreter, `pa68run` |
| **E2** | the C backend, `pa68cc` and `pa68crun` |
| **E3** | the native backend for x86-64, `pa68nc` and `pa68nrun` |
| **E4** | the interactive engine, `pa68i` and `pa68jrun` |
| **wrapper** | a shell tool around the compiler. `pa68nc` and `pa68cc` compile and link; `pa68nrun`, `pa68crun` and `pa68jrun` compile and run |

### Sessions

| Word | What it is |
|---|---|
| **session** | a run of E4 that reads **inputs**, each compiled with those before it ([repl.md](repl.md)) |
| **compiled session** | `pa68i --native`: it compiles the inputs and loads the code into its own process. Without the switch they are interpreted |
| **JIT engine** | a whole program run in that way, by `pa68jrun` |

### In a browser

| Word | What it is |
|---|---|
| **the browser's engine** | E1 built for WebAssembly, `pa68run.wasm` ([web.md](web.md)). It refuses `LONG REAL` and C functions |
| **glue** | `web/pa68.js`, which answers that engine's questions to the system from a file system in memory |
| **web package** | the page that runs programs in a browser, as a release carries it: `pa68-VERSION-web.tar.gz` |

### What a tool says

| Word | What it is |
|---|---|
| **check set** | the checks of a run that can be switched: `bounds`, `overflow` and `real` ([options.md](options.md#the-checks)) |
| **diagnostic code** | the name of a message: `E-` refuses a program, `W-` warns, `F-` is a failure of a run ([diagnostics.md](diagnostics.md)) |

## The implementation

### Stages

| Word | What it is |
|---|---|
| **bootstrap compiler** | GNU Algol 68, `ga68` |
| **stage 0** | the compiler and its tools, compiled by the bootstrap compiler |
| **stage 1** | the compiler compiled by stage 0, natively or through C |
| **fixpoint** | stage 1 compiles the compiler to the same text as stage 0 does |
| **bootstrap base** | the modules that `ga68` compiles directly |
| **bootstrap-safe dialect** | the part of the language that every text compiled by `ga68` keeps to |

[bootstrap.md](bootstrap.md) describes them all.

### The compiler

| Word | What it is |
|---|---|
| **IR** | the typed intermediate representation that all four engines run ([ir.md](ir.md)) |
| **lowering** | the pass that makes the IR from the checked program |
| **optimiser** | the pass that rewrites the IR under `--opt` |
| **emitter** | what writes C or native text from the IR |
| **hole** | an operation of the IR that the engines carry out by its name (`hole_names` in `src/ir/ir.a68`). The prelude reaches the runtime through them. A formal hole is something else |

### The runtime

| Word | What it is |
|---|---|
| **runtime** | all of `rt/`: the prelude and the library, and what follows here |
| **runtime core** | `rt/core`: PA/68 text, compiled through C |
| **pool** | the worker threads that run tasks, in the C runtime `rt/c`, which has the fibers too ([The pool](cabi/pool.md)) |
| **system layer** | `rt/sys`, in Rust: files, the process, and the heap with its **[collector](native/collector.md)** |

### Storage

| Word | What it is |
|---|---|
| **frame** | a routine's storage: on the machine stack, for the program and modules in static storage, for a frozen environment on the heap |
| **prologue** | the code at a routine's entry. It clears the places of the frame that may hold a pointer |
| **frame map** | the list of those places, which the collector reads |
| **data stack** | a stack of its own, from which [`LOC` generators](cabi/storage.md#the-data-stack) take |

## Checks

### The files of a test

A **golden** is the expected output of a test, in a file beside it.

| File | What it holds |
|---|---|
| `.out`, `.diag` | the standard output, the standard error |
| `.in`, `.flags` | the standard input, the switches |
| `.left` | what the program, or a session, leaves in its directory |
| `.env` | the environment, for the transcript of a session |

[The rules of the checks](validation/rules.md) say how a test is run and compared.

### The runs

| Word | What it is |
|---|---|
| **the whole check** | `make check`. It has two halves, `check-one` and `check-two`, which may run side by side |
| **the nightly**, **the matrix** | `make nightly`: every check, and every generator at length, with a report ([validation.md](validation.md#the-nightly-matrix)). It runs behind the landings of a day |
| **cost check** | a check that bounds what something costs: storage, page faults, instructions or time ([the rules](validation/rules.md#checks-that-bound-a-cost)) |
| **timing check** | a cost check for time. It compares within a round, and bounds [the median over the rounds](validation/rules.md#checks-that-bound-a-time) |
| **NOT HAD** | the line of a check that could not have its figure on the machine as it was: neither a pass nor a failure |
| **FLAKE** | the line that a harness prints where a tool died by itself and was run again |

### Generated programs

A generator writes programs, and every engine runs them. A **seed** fixes what it draws.

| Generator | What it writes |
|---|---|
| `a68gen.py` | programs in the profiles `report`, `pa68` and `ga68` |
| `ffi-gen.py` | calls of C functions; a C program makes the same calls |
| `mod-gen.py` | modules, against a model of Companion M |
| `mod-life.py` | how long what a module declares may be used |
| `par-gen.py` | parallel clauses |
| `publics-gen.py` | modules that publicize routines, compiled whole and apart, against a model |

[Generated programs](validation/generated.md) has them all.

### What a result is compared with

| Word | What it is |
|---|---|
| **oracle** | another implementation, Algol 68 Genie (`a68g`) or GNU Algol 68 (`ga68`), or a **model**: a program written apart from the engines |
| **corpora** | other suites of programs, run as tests |
| **allow-list** | the programs of a corpus that PA/68 rightly refuses, each with its reason |
| **MC Test Set** | D. Grune's Revised MC ALGOL 68 Test Set, from <https://www.algol68.org>. It is not in the repository |
| **`known:`** | the mark of an open defect in the table for that set, `tests/mcts/expect.txt` |

[Oracles and corpora](validation/oracles.md) has more.

### Checking the checks

| Word | What it is |
|---|---|
| **planted defect** | an edit that breaks the implementation on purpose, to show that a test catches it |
| **defects run** | a copy of the implementation for each planted defect. It says which check caught it, or that it was **missed** |
| **A/B** | the same inputs through the builds before and after a change, compared: only what was meant may differ |

## The project's names

They stand in the commit messages, the change log and the comments of the sources.

| Word | What it is |
|---|---|
| **slice** | one change. Its name is a letter or two with a number, `X236`, and a letter behind that for a part, `X241c`. The commit's subject begins with it, and the commit's message is its full account |
| **work package** | the slices with the same letters: `X` for most, `MC`, `M`, `F`, `SL`, `V` and others |
| **D-number** | a recorded decision about the language or the tools: `D80`. What it says was decided there, and not derived from the Report or the Foundation |
| **review** | an independent reading of a change before it lands |
| **finding** | what a review found, numbered: `F1`, or `O1` for an old defect. Each is repaired, named in the roadmap, or decided |

### Releases

| Word | What it is |
|---|---|
| **release stages** | Alpha, Beta 1, Beta 2 and `1.0.0`. The roadmap has the conditions of each, and in "Beta 1: the gate" what Beta 1 still needs |
| **`[Beta 1]`**, **`[Beta 2]`**, **`[later]`** | at the head of an item of the roadmap: the stage it belongs to |
