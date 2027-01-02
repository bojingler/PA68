# The documents of PA/68

What lies where, by the question you have.

The language itself is defined in `spec/`: the Foundation Specification, and its companions on modules, the foreign
interface, vector storage and diagnostics.

## Using PA/68

| Your question | Document |
|---|---|
| Which switches does a tool take, and what does its status mean? | [options.md](options.md) |
| How is a program made, run and linked? | [options/programs.md](options/programs.md) |
| What can the text of a program ask for? | [options/pragmats.md](options/pragmats.md) |
| Which environment variables are there? | [options/variables.md](options/variables.md) |
| What does this code (`E-`, `W-`, `F-`) mean? | [diagnostics.md](diagnostics.md) |
| — for the syntax and the modes, with what to write instead | [diagnostics/syntax.md](diagnostics/syntax.md) |
| — for deterministic bodies and pure routine texts | [diagnostics/bodies.md](diagnostics/bodies.md) |
| — for modules and calls of C | [diagnostics/modules.md](diagnostics/modules.md) |
| — for warnings, and for failures of a run | [diagnostics/runs.md](diagnostics/runs.md) |
| How do I try things out in a session? | [repl.md](repl.md) |
| How are modules found, elaborated and compiled? | [modules.md](modules.md) |
| What does PA/68 leave out, what do I write instead, and what does it add? | [differences.md](differences.md) |
| What does the library offer? | [libraries.md](libraries.md) |
| — for rows of numbers: arithmetic, maps, reductions, scans, sorts | [libraries/rows.md](libraries/rows.md) |
| — for texts, characters, UTF-8 and texts of C functions | [libraries/texts.md](libraries/texts.md) |
| — for searching long rows of my own, and for the facts of the machine | [libraries/kernels.md](libraries/kernels.md) |
| Where do random numbers come from? | [libraries/random.md](libraries/random.md) |
| How are my program's C libraries and symbols found? | [foreign.md](foreign.md) |
| How do files, print and formats behave? | [transput.md](transput.md) |
| — for channels, books, positions, rows and strings as books | [transput/files.md](transput/files.md) |
| — for event routines, and what their answers do | [transput/events.md](transput/events.md) |
| — for what a format may say | [transput/formats.md](transput/formats.md) |
| — for the texts of numbers, and binary transput | [transput/values.md](transput/values.md) |
| — for when output is seen, pipes, and a full device | [transput/streams.md](transput/streams.md) |
| What can I expect of reals? | [floating.md](floating.md) |
| How do I put rows on a graphics processor? | [vec.md](vec.md) |
| — for what a program reports of its devices | [vec/report.md](vec/report.md) |
| How do I run programs in a web browser, and what do they lack there? | [web.md](web.md) |
| What may a deterministic body or a pure routine call? | [purity.md](purity.md) |
| What does this term mean? | [glossary.md](glossary.md) |

## Working on PA/68

`CONTRIBUTING.md` says how a change is made. These documents say how things work.

### The compiler

| Your question | Document |
|---|---|
| How does PA/68 compile itself, and which language may the compiler's sources use? | [bootstrap.md](bootstrap.md) |
| What does the front end hand to the engines? | [ir.md](ir.md) |
| What do bodies and pure routine texts take along? | [ir/captures.md](ir/captures.md) |
| How are modules lowered? | [ir/modules.md](ir/modules.md) |
| What does `--opt` do? | [ir/optimiser.md](ir/optimiser.md) |
| How do I read the IR beside its source? | [ir/listing.md](ir/listing.md) |
| Which bodies can a device run? | [ir/devices.md](ir/devices.md) |

### The runtime and native code

| Your question | Document |
|---|---|
| How are values represented? | [cabi.md](cabi.md) |
| Where does a value lie, and how is it assigned? | [cabi/storage.md](cabi/storage.md) |
| Which bounds may a row have? | [cabi/rows.md](cabi/rows.md) |
| What does the C text of a routine look like? | [cabi/routines.md](cabi/routines.md) |
| How is a C function called? | [cabi/foreign.md](cabi/foreign.md) |
| How does C call back? | [cabi/callbacks.md](cabi/callbacks.md) |
| How does a failure leave a task or a stack? | [cabi/failures.md](cabi/failures.md) |
| What do groups, loops, futures and `PAR` become? | [cabi/tasks.md](cabi/tasks.md) |
| Who runs a task, and who sleeps? | [cabi/pool.md](cabi/pool.md) |
| How is native code made, and how does the collector work? | [native.md](native.md) |
| How does the IR become assembler text? | [native/emitter.md](native/emitter.md) |
| What does `gdb` show of a program, and how is that made? | [native/debugging.md](native/debugging.md) |
| What are the symbols, and what is position independent? | [native/objects.md](native/objects.md) |
| What is in a frame, and what does an entry pay? | [native/frames.md](native/frames.md) |
| Where do stacks lie, and where do they end? | [native/stacks.md](native/stacks.md) |
| When does the collector run, and what does it read? | [native/collector.md](native/collector.md) |
| Where does the heap's storage come from? | [native/heap.md](native/heap.md) |
| How is storage on a device collected? | [native/domains.md](native/domains.md) |
| Which instructions may a build use? | [native/processor.md](native/processor.md) |
| Which loops are packed, and which reals have registers? | [native/loops.md](native/loops.md) |
| How does the pool ask about tasks? | [native/tasks.md](native/tasks.md) |
| What keeps the interpreter fast? | [native/interpreter.md](native/interpreter.md) |
| How is the page for web browsers built, tested and published? | [web/page.md](web/page.md) |
| How is the interpreter made for WebAssembly? | [web/inside.md](web/inside.md) |

### Inside the library, sessions and reals

| Your question | Document |
|---|---|
| How does the library work inside? | [libraries/inside.md](libraries/inside.md) |
| How does a session work inside? | [repl/inside.md](repl/inside.md) |
| How do files, events and streams work inside? | [transput/inside.md](transput/inside.md) |
| How is a format read? | [transput/pictures.md](transput/pictures.md) |
| How do the engines keep the rules for reals? | [floating/inside.md](floating/inside.md) |

### Devices

| Your question | Document |
|---|---|
| How is a computation offered to a device, and divided with the processor? | [vec/offer.md](vec/offer.md) |
| Where does storage shared with a device lie, and when does it move? | [vec/scheduler.md](vec/scheduler.md) |
| How do loops run on a device? | [vec/bodies.md](vec/bodies.md) |
| Which loops go to a device, and what do they learn? | [vec/place.md](vec/place.md) |
| How are OpenCL and CUDA used? | [vec/backends.md](vec/backends.md) |
| Is what a device computes right? | [vec/verify.md](vec/verify.md) |
| How are devices simulated? | [vec/simulated.md](vec/simulated.md) |
| How are devices checked? | [vec/checks.md](vec/checks.md) |

### The checks

| Your question | Document |
|---|---|
| How is all this checked? | [validation.md](validation.md) |
| Which rules does a check keep, and what ends a program that runs away? | [validation/rules.md](validation/rules.md) |
| How is checked what no output shows? | [validation/properties.md](validation/properties.md) |
| How are programs generated? | [validation/generated.md](validation/generated.md) |
| What are the engines compared with? | [validation/oracles.md](validation/oracles.md) |
| Which tests hold the Foundation's test lists? | [testlists.md](testlists.md) |
| Which hold those of the extensions' words, modes and clauses? | [testlists/extensions.md](testlists/extensions.md) |
| Which hold those of the callbacks? | [testlists/callbacks.md](testlists/callbacks.md) |
