# Validation: the matrix, the generator and the oracles

PA/68 is validated by running programs on everything that can run them and comparing (Foundation §10.7): the four
engines (E1 the reference interpreter `pa68run`, E2 the C backend `pa68crun`, E3 the native backend `pa68nrun`, E4 the
JIT `pa68jrun`), with and without the optimiser (`--opt`), under one and many workers (`PA68_WORKERS`), under the check
sets, and against the external oracles Algol 68 Genie (`a68g`, from the prerequisite cache) and GNU Algol 68 (`ga68`,
the bootstrap compiler). What the goldens fix, the goldens check; what they leave open, the differentials check: every
program must behave the same everywhere, byte for byte, except where the Report permits alternatives (category 2 of
§10.4: those programs are allowlisted and compared against their outcome sets by hand).

## The suites (`make check` and beyond)

| Target | What it compares |
|---|---|
| `check-run`, `check-c`, `check-native-run`, `check-jit-corpus` | each engine over the corpora (GCC's Algol 68 testsuite, MCTS) and the own programs, with goldens where they exist |
| `check-web` | the reference interpreter built for WebAssembly (the browser's engine, `doc/web.md`) under Node: the run tests, the transput tests, the library and module tests, the corpora and `tests/web`, and with the optimiser the transput tests and `tests/web`; every declaration of the prelude whose modes hold a `LONG` real or complex, refused at the program's line (`tests/tools/weblong-check.py`); programs that use the memory up with strings of many lengths, each ended with status 71 (`tests/tools/webfull-check.py`); the tests that configuration refuses (`LONG REAL`, a C function, a file of the machine, memory beyond 4 GiB, a nesting beyond the WebAssembly engine's stack) are listed in `tests/web/refused.txt` and must fail as their kind says (`run-check.py --refused`); without the toolchain of `contrib/download_prerequisites --only wasm` it says "not tried" and ends with 0 |
| `check-interp-c` | the reference interpreter compiled by PA/68 through C, on the run tests: a large program of the C path, whose values are united ones. `check-c` runs it beside its corpora. `check-c` also reads the C texts for a `long double` inside a union (`doc/cabi.md`, "A long real inside a union") |
| `check-examples` | the examples of the browser's page (`web/examples`) on the engines of the command line, with the optimiser and without it, as a user runs them |
| `check-webpage` | the browser's page as its package holds it (`doc/web.md`, "Its check"): its files, every example and the page's own claims through its worker under Node, a server's troubles, and the page worked by keys and clicks in a headless browser where `WEB_BROWSER` names one; without the WebAssembly toolchain it says "not tried" and ends with 0 |
| `check-shipped` | the reference interpreter and the interactive engine that an installation ships, which PA/68 builds (stage 1, D108): the run tests and the corpora as `check-run` runs them, the transcripts of `tests/repl` in both modes as `check-repl`, and what that interpreter allocates for an interpreted operator and a call (`tests/tools/interpalloc-check.py`, X179) |
| `check-diff-engines`, `check-diff-native`, `check-opt-corpus` | E1, E2 and E3 against each other over the corpora and the own programs; E2 against E3 with the overflow check; the three with `--opt` |
| `check-workers` | the parallel programs on both compiled engines under 1, 4 and 128 workers, and under the collector's stress mode |
| `check-maps` | maps packed by the native emitter (X171): which loops of `tests/simd/maps.a68` are packed at every level (`packs-check.py`), the instructions a level's texts hold (`levels-check.py`), `tests/simd` on every engine and level, the maps of a parallel loop under the collector's stress mode, the start check of a level above the build's, the gain against the scalar loop (`mapcost-check.py`) |
| `check-par`, `fuzz-par` | generated programs of nested parallel clauses: the reference interpreter against the compiled engines, whose runtime has the same discipline written a second time (below) |
| `check-modgen`, `fuzz-mod` | generated programs with modules declared in ranges and in packets: every engine, the reference interpreter too, against a model of the facility that says what each program prints (below) |
| `check-modlife`, `fuzz-modlife` | lifetimes of what modules declare: what may leave an access clause and the range that declares the module, on every engine, against the rule of the reviews of M2c-2 and M2d-1 (a leak ends with `F-scope` everywhere, a plain value comes out; below) |
| `check-sep` | separate compilation (M3, `spec/modules.md` section 10): the hand tests of `tests/sep` (packets compiled for linking, programs against their interfaces, the links of objects and what the wrappers refuse, the scopes of what a module compiled separately hands on) on the six engines, and natively and through C under the collector's stress mode; and every program of `tests/sep` and `tests/septime` compiled against the interfaces and against the sources, the optimiser's account and the diagnostics compared (`tests/tools/interface-check.py`) |
| `check-septime` | a program of separately compiled modules as fast as compiled whole (D99): the eight workloads of `tests/septime` natively and through C, with the optimiser and without, both programs linked at one grid of placements (natively the program's routine moved 8 ways and the modules' routines 4 ways, by skips in front of them; through C all the code of the program's text 8 ways and the modules' code 4 ways, in steps of 16 bytes behind the head of the text and every alignment of 32 or 64 bytes the C compiler made and every function's own alignment of 16 (X191: no-operations behind a loop's alignment made the assembler encode jumps across them longer, and the functions behind moved by 4 to 16 bytes more than the grid's step), and every routine and thunk of the program's text checked to have moved: X178a) and run in turns pinned to one processor; the least time of the separate program at most 2 % and 5 ms above the whole one's (`tests/tools/septime-check.py`). About an hour: a step of the nightly matrix, not of the whole check. The 3.8 % of `mapper` through C with `--opt` (D107) was where the code lay: the thunk of its parallel loop, the same code whole and separately, stood at another place in every placement of the grid before X178a, which moved the program's routine alone; with the whole text moved the row reads 0.998 with --opt and without. Link-time optimisation of the separately compiled objects gains nothing there (no workload ran faster than compiled whole, bigcall 2.9 % and many 3.6 % slower, pa68cc half again as long) |
| `fuzz-trims` | generated trims and revised lower bounds of rows of one to three dimensions, with and without elements, at the ends of the integers: every engine against a model in exact integers (`tests/tools/trims-gen.py`; the table of `check-limits` is drawn by quota from the same generator) |
| `check-mcts` | the MC ALGOL 68 Test Set, where the workspace has the file: every program on three engines against a table of outcomes and output hashes (below) |
| `check-fp`, `check-fp-stage1` | the determinism suite: bitwise results of arithmetic, functions, conversions and reductions across the engines (§10.9), also on the stage-1 interpreter, whose frames for an instruction and for a hole, the size of a value and what the accessors of the mode table copy are bounded there from its native text (`tests/tools/interpframes-check.py`; `doc/native.md`, "What a frame costs", "What the interpreter an installation ships pays") |
| `check-math` | the elementary functions against MPFR, in every format, fast and slow path, directly and through the prelude (`doc/floating.md`) |
| `check-fuzz`, `fuzz` | generated programs across the engines and the oracles (below) |
| `check-fixpoint`, `check-fixpoint-c` | the compiler compiled by itself, natively and through C: what a stage-1 compiler makes of every source of the toolchain is byte-identical to what stage 0 makes of it, as C text, as native text and as IR dump (the native text since X23: until then no check ran the native emitter of a self-compiled compiler, and one built through C could not emit native code) |
| `check-self` | the compiler's sources through its own front end; no module, driver or library applies an identifier before its declaration is elaborated (`tests/tools/forward-use.py`: a routine called early is tolerated by GNU Algol 68 and the native backend and fails on the C backend and the reference engine); the interpreted parser against the compiled one |
| `check-options` | the overview of the switches (`doc/options.md`) against the drivers' own option tables, the names of the checks, the tuning items, the processors and the targets, both ways; the document's command lines run as they stand; what every tool and wrapper answers to `--help` and to a switch it does not take (status 2, one line), a value switch without its value, a lone `--`, and that an engine hands what stands behind its program on to the program; the wrappers' own switches (`-o` and `-L` without a value, `-o` given to a wrapper that runs the program, a wrapper given nothing, a program made and run with its file behind a lone `--`) |
| `check-codes` | the catalogue of the diagnostic codes (`doc/diagnostics.md`) against the tree, both ways: every code a source of the compiler, the runtimes or the prelude can write is a row, and every row is written by a source or marked never issued or retired; the pass a row names is the one whose source writes it; the test a row names shows the code in its golden, and a row that names none has a code no golden shows; every code of a golden, of a document or of a check tool is a row; the statuses of the failures are the runtimes' and `doc/options.md`'s; first the checker itself on texts with one defect each (`tests/tools/codes-check.py`) |
| `check-testlists` | the Foundation's test lists (`doc/testlists.md`: section 10.3's lists for Amendments 2 to 5, Amendment 1's rule of §4.3, §10.4's category 4) against the tree: every row quotes words the Foundation has and names tests that a target of the whole check named in the row runs, in the configurations of §10.7 it claims (read from the Makefile's recipes); then the runs the lists ask for that no other target makes (at four and 128 workers, the deadlock tests with durable callbacks on every engine, the `LONG` forms on the interactive engine and the interpreter PA/68 built) |
| `check-skill` | the published skill for Claude sessions (`skills/pa68`): every complete program on the reference interpreter and natively against the output it shows, every refused text and failing program against the code it names, every command line as it stands, every example through the house style; first the checker itself on texts made to fail, among them a program that only one of the two engines gets wrong, each way (`tests/tools/skill-check.py`) |
| `check-operators` | the operators of the Report's standard prelude (RR 10.2.3, 10.2.4, 10.2.1.n, o) and its constants and functions (10.2.1, 10.2.3.12), at every length in every representation PA/68 has, through the front end: each applied to values of exactly the Report's operand modes, its yield taken by an operator declared for that mode alone (a firm position: no widening), and a dyadic one's priority bracketed by two operators of the priorities around it; what the Report has and PA/68 lacks stands in the tool with its reason; first the checker on copies of the prelude with an operator taken out, a priority, a yield and an operand mode put wrong (`tests/tools/operators-check.py`, X166); and the sizes beyond the platform's: with `--fold-sizes` the same checks at `LONG LONG LONG` and `SHORT SHORT SHORT SHORT` pass as at the longest and shortest sizes, without it every declaration of such a size is `E-SYN-61` and nothing else is said (X168) |
| `check-install` | `make install` into a scratch directory outside the build and the tree, the installation moved to a directory whose name goes beyond ASCII, and from there the README's first program by `pa68nc`, `pa68cc`, `pa68nrun`, `pa68crun`, `pa68run`, `pa68jrun` and `pa68i --native` (the installed `pa68run` and `pa68i` the build's stage-1 ones, D108), a module of the library, a program for GNU Algol 68 with `--gnu`; no text of the installation names the build or the tree, and under `strace` (where it may run) nothing of either is opened (X135) |
| `check-level` | the processor's level (X170a, X170b): its decision from `cpuid`'s words and XCR0 (every feature and every state taken out in turn), this machine against `/proc/cpuinfo`, `PA68_ISA` lowering and never raising it (`tests/native/isa_test.c`); every object, archive and program of the build, of an installation made from it and of a program compiled natively and through C read from their disassembly, function by function, against the build's level, but where a rule of `BASELINE_RULES` says why (`tests/tools/baseline-check.py`, first on objects compiled here for each level, AVX-512 on 256-bit registers and its masks in VEX, FMA4, AES, a function for every class of instruction of no level, and a linked program); the same objects read a second time by the opcode bytes (`tests/tools/opscan.py`, with its own function for every class); `share/pa68/level`; the start check of every program of the stage, of both compiled engines and of the run wrappers under every `PA68_ISA` (`tests/tools/floor-check.py`) |
| `check-cuda-tools` | the CUDA Toolkit as a judge where it is installed (X199, D113), without a device: the runtime's PTX names a rounding for every floating-point operation, and `ptxas` takes it for seven architectures and writes the same machine code with contraction allowed as without (`tests/tools/ptx-check.py`); our declarations of the driver's entries and numbers against `cuda.h` (`tests/tools/cudah-check.py`); each with its planted defects. On the device `make check-vec-device` adds `compute-sanitizer` (`doc/vec.md`, "The CUDA Toolkit as a judge") |
| `check-simd` | the runtime's vector kernels (X170c): every form of every kernel against plain loops, at the lengths 0 to 70 and around every width and node size, rows off by one to seven elements and with strides, the told rows of the sums (the other halving, the sum from left to right and the eight-lane sum told at every length they are reached at; `tests/native/simd_test.c`); generated programs over every routine that gives its work to a kernel, local and heap rows from their first and their third element and columns of matrices, on the reference interpreter (which declines every kernel), natively at the processor's level (and at every lower level the build can run) with and without `--opt`, through C and the JIT, bit for bit, the programs' own plain loops, the form and the calls taken and declined, a long row at sixteen workers (`tests/tools/simd-check.py`); bounds on what the kernels save, which the build before fails, the program where the tool runs, the cases of a call timed in rounds beside the loop they are measured against and every ratio the median of five runs, so that a validation's lanes beside it cannot fail it (`tests/tools/simdcost-check.py`, X178b); the library's tests natively below the processor's level where the build can run them |
| `check-baseline` | the list of the levels below the build's held against the levels a build can be made for (`floor-check.py --lower`), then a build of the tree for each (`PA68_MARCH=x86-64-v3` and `x86-64`, in `BUILD/x86-64-v3` and `BUILD/x86-64`), side by side, and its `check-level`: no instruction beyond its level, its start check passing it (about two minutes for both side by side, most of it the builds; the builds' whole checks are steps of the nightly matrix) |
| `check-start` | what the start of a program costs (X96, `doc/native.md`): the constants of the elementary functions are the numbers meant, and limb for limb those of before; the compiler's rule for what a runtime core holds and elaborates, on small cores compiled, linked and called, and on the core itself; the runtime's reader of the platform record against a model on generated systems, read once a process, and the record of the prelude on every engine; the page faults and the time of a start, natively and through C, against a C program that does nothing (a start takes 94 to 155 page faults above that program's and 2.0 to 2.3 times its time; bounded at 220 and 3.5) |
| `check-gc`, `check-dwarf`, `check-repl`, `check-jit`, `check-lib`, `check-purity`, `check-dispatch`, `check-style`, `check-prelude`, `check-limits`, `check-ffi` | the collector under stress with what a collection frees and gives back filled, and the page faults and the resident set of programs that allocate and of free storage in pieces (X97, `tests/tools/heapcost-check.py`), the debugging information, the REPL transcripts on both engines, the JIT, the libraries, the purity classification, the dispatch tables, the house style, the generated prelude current, the limits that end a program which runs away with memory, the foreign interface: the reference interpreter's caller of C functions tried from C (arguments on the stack, every kind of result, 128-bit integers, long double, the loading of libraries); the programs of `tests/ffi` with a library of C functions of their own (`tests/ffi/ffitest.c`, named in a link pragmat and found through `-L`) on the four engines and the interpreting session, the compiled ones with the optimiser too; a C function and a library that do not exist, on every engine (the calls of the C library's own functions are run tests: `tests/run/foreign.a68`; the long double values beyond binary64 run on the stage-1 interpreter in `check-fp-stage1`); and 24 seeds of generated calls of C functions (`tests/tools/ffi-gen.py`, below) |

The litmus programs of §4.4.6 (L1–L4) are own tests (`tests/run/par_l*.a68`) with the specification's outcomes as
goldens, run by every engine target and by `check-workers`.

How the checks themselves behave (the rules a new check keeps, 2026-11-11):

- A check writes nothing into the source tree, not even a file's own text back: a new time stamp on a module makes the
  next `make` rebuild the compiler under whatever runs beside it. What a check generates lies in a temporary directory
  or under the build directory.
- Every program run has a `TMPDIR` of its own (`run-check.py`, `diff-check.py`), removed afterwards; a test that needs a
  scratch file takes its place from there (`getenv ("TMPDIR")`), never a fixed name in `/tmp`, so that two checks at
  once do not meet. The wrappers `pa68crun` and `pa68nrun` put their executables there too. A `FILE.left` beside a test
  fixes what the program leaves there (a line `== NAME` for a file, its text behind it): what a program put into a
  file it never closes is seen nowhere else. A session transcript has such a directory too (`repl-check.py`).
- A tool that dies on itself is no result of the program: the first-stage compiler on its own runtime check, the C
  compiler on an internal error, the system's assembler refusing the text the C compiler wrote (a temporary file
  `ccXXXXXX.s`; once for the MC Test Set's numr10 through C, beside a defects run; never the native engine's own
  text, which is named after the program) (`limited.tool_crashed`). Every harness runs the tool once more and prints a
  line `FLAKE`; a validation's scan counts such lines, so one is looked at and not lost. `tests/tools/flake-check.py`
  (in `check-limits`) puts a `cc` of its own first on the path: refused once, the harness passes and runs it again;
  refused always, it fails; the native engine's text refused, it fails and runs nothing again (V12).
- Every program run has a time limit, and the limit ends the whole process group (`tests/tools/limited.py` for the
  tools that run one program at a time): a program that does not end is a failure of that program.
- The whole check is two halves that may run side by side (`make check-one` and `make check-two` at once;
  `make check` is the two, one after the other; `make print-checks` lists the targets). What makes that right is
  said where the Makefile names them: every target writes only files of its own in the build directory, every
  program has a directory of its own, and what both halves need (stage 0 and the runtime: `make all`) is made
  before either starts. A new target goes into one of the two lists, and one that writes where another target or
  `make fuzz` writes goes into the same half as that one. The halves are to take about the same time, since a
  validation waits for the longer: a target is placed by what they take (the nightly times every target alone; in a
  validation of 2026-11-23 the first half took 12 minutes and the second 6, until `check-lib` went to the second,
  V11). A check tool that runs many programs runs them side by side (`--jobs`), each in a directory of its own.
- A recipe that runs parts of a check side by side starts them through `tools/parts.sh`. Whatever ends the recipe, an
  interrupt included, ends its parts and everything they started (`tests/tools/parts-check.py`, in `check-limits`).
- Every program a recipe starts runs under a stack limit, which it hands on to whatever it starts (`tools/limits.sh`,
  the shell of the Makefile's recipes: `PA68_STACK_KB`, 8 GiB unless set): a tool or a program that recurses without
  an end fails by itself and does not take the machine's memory. The tools used to lift the stack limit altogether
  (the stage-0 compiler's stack grows with its input; the compiler on itself needs 0.36 GiB): a recursion without an
  end in the compiler then took 120 GiB in half a minute and the machine's 876 GiB in three, and the kernel ended a
  process of its own choosing. The wrappers `pa68cc`, `pa68nc` and `pa68jrun` ask for the same stack when they are
  used by hand, and since X91 every program of the bootstrap stage asks for itself when it starts
  (`src/sysio/ownstack.c`, linked into each of the Makefile's `PROGRAMS`): its soft limit becomes `PA68_STACK_KB`
  or the hard limit where that is lower; where the limit had to grow the program executes itself once more,
  because the system lays the address space out from the limit it finds at exec (whatever the limit becomes
  later, the stack meets the mappings below it after 128 MiB and a distance drawn at random: a limit raised in
  place holds by chance), and where there was none it is set in place.
  A program that PA/68 compiles has its local rows on the data stack of the runtime and needs none of it.
- How the tools of the bootstrap stage read their texts (X98). Until X98 such a tool read every text a byte a
  system call (the bootstrap compiler's library answers one request for a whole file so): 276 383 calls of
  `read` for the standard prelude in every compilation, in every tool. One compilation alone paid 0.03 s for
  it, of 0.47. Side by side the price depended on how the file of the prelude had been written, because the
  processes contend in the system for what holds the pages of the one file they all read. The same text in
  files that were written differently, native compilations of a program of one line, so many at a time, the
  wall time and the system time of all together, with the tools before X98 and with those of X98 (measured in
  turns in one go; the last column is the system time of so many programs that do nothing but read the file a
  byte a call; a copy written line by line and a copy in a tmpfs cost as the tree's file does, at most 1.13 of
  its time):

  | at a time | the file of the prelude | wall s before | with X98 | system s before | with X98 | readers alone, system s |
  |---|---|---|---|---|---|---|
  | 1 | as git wrote it (the tree's) | 0.43 | 0.41 | 0.20 | 0.17 | 0.03 |
  | 1 | copied by `cp` | 0.47 | 0.44 | 0.21 | 0.18 | 0.03 |
  | 1 | written in one piece | 0.48 | 0.44 | 0.21 | 0.19 | 0.03 |
  | 8 | as git wrote it (the tree's) | 0.60 | 0.55 | 2.38 | 2.07 | 0.54 |
  | 8 | copied by `cp` | 0.64 | 0.48 | 2.96 | 1.86 | 1.12 |
  | 8 | written in one piece | 0.67 | 0.47 | 3.46 | 1.87 | 1.18 |
  | 32 | as git wrote it (the tree's) | 1.04 | 0.96 | 22.18 | 21.88 | 4.05 |
  | 32 | copied by `cp` | 1.29 | 0.96 | 28.71 | 21.91 | 13.53 |
  | 32 | written in one piece | 1.41 | 0.97 | 35.45 | 22.03 | 15.46 |
  | 64 | as git wrote it (the tree's) | 1.87 | 1.80 | 95.09 | 95.47 | 12.86 |
  | 64 | copied by `cp` | 2.26 | 1.81 | 110.28 | 95.94 | 44.53 |
  | 64 | written in one piece | 2.75 | 1.85 | 153.35 | 98.93 | 60.56 |

  So a tree whose prelude had been made anew (`make prelude` writes the file in one piece) paid about a third
  more for its compilations side by side than a tree that git had written, for the same text, and two whole
  checks of two trees measured the two files of their preludes as much as the trees: X96's check took a minute
  and 3500 s of system time more than the check of its base, twice, and nothing in X96 was the cause. With the
  text taken in one block (`doc/bootstrap.md`, the module `HOSTTEXT`) every file costs the same. A timing of
  compilations side by side on a build before X98 has to name the copy of the prelude it read.

  `tests/tools/reads-check.py` (in `make check-limits`) keeps it so. It compares the module with the bootstrap
  compiler's library on files made for it (every code of ASCII, null characters, random texts from two bytes
  to a megabyte, UTF-8 that is well formed and that is not, a byte beyond ASCII as the first, a middle and the
  last one of a long text, an empty file, a directory, a file that ends before the size asked for), through a
  program that the bootstrap compiler builds with the module's objects (`tests/native/hosttext_probe.a68`);
  for a file of ASCII the expected text is worked out from the bytes without either. And it counts, before the
  C library (`tests/native/countreads.c`), the calls of every program of the stage on a usual text: no read of
  one byte but from the standard input, at most 128 calls of `read` and `pread`; the tools before X98 fail
  that with 276 383 reads each. A new program of the stage gets a line in the check's table (the check says
  so). What the system time of compilations side by side is made of now is the storage of the compiler: 253 000
  page faults a compilation, and 0.70 s of system time each at 32 at a time where one alone takes 0.19 (the next
  item).
- What a compilation asks of the system (X99). A tool of the bootstrap stage is a program of the bootstrap
  compiler: it copies a row wherever the row is yielded, given as a value or ascribed, a structure with all its
  rows, and it gives nothing back, so that what it asks of the system stays, and every page of it is a page
  fault. A compilation of a program of one line, which is the compilation of the standard prelude, asked for 896
  MB so and took 252 593 page faults. That is what the system time of a compilation is: a page fault costs 0.6 µs
  when a compilation runs alone, 0.9 with 8 at a time, 2.8 with 32 and 5.7 with 64 (a program that only asks for
  a gigabyte and writes into it pays 0.6, 1.0, 3.4 and 7.1: the processes contend in the system for pages). So a
  megabyte less is 0.15 ms of a compilation alone and 0.7 ms of one among 32, and a whole check is twenty
  thousand compilations side by side.

  Who asked was counted by source line (the tools ask `malloc` for everything: a table of its callers, loaded
  before the C library, and the lines from the symbols). It was not the front end's work on the prelude, as the
  roadmap had it, but four things, each an old rule of the bootstrap stage broken:

  - The text of a compilation, 13 MB as characters for the one line, was a string that the emitter yielded
    through the dispatcher and the driver to the routine that writes the file: copied at every step, a dozen
    times in all, and its parts before that. With the smaller things named below, 280 MB of the native
    compilation. The emitters yield the text by its name now (`HELDTEXT` of `SYSIO`: a row and how much of it is
    the text), put it together from their buffers and from the row of the chunks where these stand, and the file
    is written from the row (`put_descriptor_text` of `HOSTTEXT`: the characters one by one into a block in C,
    which holds them as UTF-8 and is written in one piece; the bootstrap compiler's library is not asked to write
    a text file any more).
  - The C emitter began the buffer of every routine's chunk at 16 384 characters: 118 MB for the 1807 routines of
    the one line, most of them the prelude's that the program does not need. A row that a generator makes is
    written when it is made, so what is asked for is paid, used or not. A chunk begins at 256 characters.
  - The facts about the modules (which node is a module, which module a call names, what the access clauses
    invoke, which modules are on the stack) were eight routines over the units, the nodes and the symbols that
    asked each other with the same rows, and every pass asked several: 115 MB of copied rows a compilation, in
    every tool behind the parser. One routine now (`module_facts` in the compilation module), whose parts read
    the rows where they stand and find each fact once; a pass calls it once and takes the fields.
  - The linked program was yielded up through five routines and given whole to every report of diagnostics, also
    to one that has nothing to report, and to the pragmat routines: 88 MB, in every tool. It is made once, on the
    heap, and handed up by its name to the tool, which takes its value; a report takes the units alone, the
    pragmat routines the nodes and the symbols.

  And smaller ones of the same kinds: the table of positions written a line a node without a string made for a
  number (36 000 lines for the one line), the unit of a token found without the units copied, the linker's merge
  reading the units where they stand, the emitters' line routines writing their pieces themselves, a buffer of
  its length for the stub of a routine that is left out.

  The lexer yields its tokens as a row of their number, copied once from the row that doubles as it grows: the
  bootstrap compiler copies a row whole wherever it is handed on, so the passes behind the lexer are handed rows as
  long as the tokens.

  The tools on a program of one line with the standard prelude (what the system counts for the run):

  | a program of one line given to | page faults before | with X99 | largest resident set before, MB | with X99 |
  |---|---|---|---|---|
  | the modes | 44 919 | 30 821 | 173 | 118 |
  | the identification | 52 605 | 35 637 | 203 | 135 |
  | the coercions | 59 354 | 40 972 | 230 | 158 |
  | the scopes | 84 499 | 53 065 | 327 | 205 |
  | the effects | 70 708 | 46 353 | 272 | 179 |
  | the lowering | 110 687 | 61 490 | 429 | 239 |
  | the lowering and the optimiser | 130 250 | 81 057 | 505 | 315 |
  | the reference interpreter | 117 141 | 63 691 | 456 | 247 |
  | the compiler through C | 187 154 | 82 337 | 731 | 322 |
  | the compiler through C, the optimiser | 203 565 | 102 832 | 795 | 402 |
  | the compiler natively | 252 593 | 115 390 | 985 | 450 |
  | the compiler natively, the optimiser | 247 509 | 122 097 | 966 | 477 |

  Side by side, so many at a time, the tools before X99 and those of X99 in turns (the standard prelude and the
  GNU names, as the harness gives both; the wall time of all together, the times and the page faults of one):

  | a program of one line | at a time | wall s before | with X99 | system s each before | with X99 | user s each before | with X99 | page faults each before | with X99 |
  |---|---|---|---|---|---|---|---|---|---|
  | compiled natively | 1 | 0.44 | 0.28 | 0.21 | 0.08 | 0.23 | 0.19 | 265 416 | 120 091 |
  | compiled natively | 8 | 0.56 | 0.31 | 0.30 | 0.11 | 0.24 | 0.20 | 264 686 | 119 364 |
  | compiled natively | 32 | 1.22 | 0.54 | 0.85 | 0.29 | 0.28 | 0.21 | 264 608 | 119 286 |
  | compiled natively | 64 | 2.35 | 1.00 | 1.86 | 0.63 | 0.34 | 0.27 | 264 595 | 119 273 |
  | compiled through C | 1 | 0.32 | 0.21 | 0.14 | 0.06 | 0.17 | 0.15 | 192 898 | 85 330 |
  | compiled through C | 8 | 0.39 | 0.24 | 0.19 | 0.08 | 0.18 | 0.15 | 192 169 | 84 601 |
  | compiled through C | 32 | 0.82 | 0.40 | 0.56 | 0.21 | 0.20 | 0.16 | 192 092 | 84 523 |
  | compiled through C | 64 | 1.59 | 0.71 | 1.22 | 0.42 | 0.25 | 0.21 | 192 078 | 84 510 |
  | run by the reference interpreter | 1 | 0.22 | 0.18 | 0.08 | 0.04 | 0.13 | 0.13 | 119 776 | 66 281 |
  | run by the reference interpreter | 8 | 0.27 | 0.21 | 0.12 | 0.06 | 0.14 | 0.13 | 119 049 | 65 555 |
  | run by the reference interpreter | 32 | 0.53 | 0.34 | 0.33 | 0.17 | 0.16 | 0.14 | 118 970 | 65 477 |
  | run by the reference interpreter | 64 | 0.98 | 0.54 | 0.70 | 0.29 | 0.20 | 0.18 | 118 958 | 65 465 |

  The compiler on its own sources, which the fixpoints and the first-stage compilers compile: natively it held
  17.6 GiB and holds 6.9 (4.6 and 1.8 million page faults), through C 7.6 and 3.8. Every text is the bytes it
  was: what the tools before and the new ones write was compared for the 500 programs of the test directories
  (the compiler's text natively and through C, each with and without the optimiser, and the dumps of the six
  passes, with their statuses and messages) and for the compiler itself (77.8 MB of native text, 22.6 MB of C).

  `tests/tools/toolcost-check.py` (in `make check-limits`) keeps it so. It holds two figures of a run against
  bounds, its page faults and its largest resident set, as the system counts both (asked with `wait4`), each so
  much a kibibyte of the texts given, so that a bound grows with the prelude as the storage does. The runs: every
  tool of the table on the program of one line, with the standard prelude and again with the GNU names beside it;
  the compiler on a program of three hundred lines, natively, through C and as far as the lowering (a cost that
  grows with the program's text is seen there); a program with three modules found by their names; the session,
  interpreting and compiled, with no input and with three; the compilation of the runtime core; and the tools
  that X99 does not move (the lexer, the skeleton, the parser, the neutralizer, the restyle tool), bounded as
  they are. From run to run the page faults are the same within a part in two thousand and the largest resident
  set within a fortieth, so the bounds lie a fiftieth above the most page faults of twelve runs and a twentieth
  (and four megabytes) above the largest resident set; `--table 12` writes the table anew, which a slice that
  lowers a cost does, and one that must raise a bound says why. What would move the figures without a change of
  the tools is kept from them: the C library's settings of the allocator in the environment and the system's huge
  pages (with huge pages advised a tool takes two fifths of the page faults for the same storage: the tools
  before X99 passed the first form of this check so, which bounded the page faults alone), and every text is
  given by the name the harness gives it by, from a directory of the check's own. The storage depends on that
  name too: a tool keeps the name of a unit in what it makes for every instruction of the unit, and a prelude
  named by a path of 120 characters costs a native compilation 34 MB more than one named by 52 (the roadmap). The
  tools before X99 are beyond both bounds in every run of a tool that the slice moves, 33 of the 39, with huge
  pages advised too. `tests/tools/heldtext-check.py` compares a text written from its row with the same text
  written by the bootstrap compiler's library, on texts made for it (every character there is, in one text of
  1 112 064; every code of ASCII; sizes around the powers of two up to a megabyte; characters beyond ASCII in the
  text, in the head, in both; all of them in one run in a mixed order; the bytes worked out by the tool), through
  a program that the bootstrap compiler builds with the module's objects (`tests/native/hosttext_put_probe.a68`).
  `tests/tools/positions-check.py` reads the tables of positions of three texts that end in a declaration: a node
  stands at the last token of such a text, and has the program's unit.

  One thing a user can see has changed with it, and is wanted: a tool that cannot write its text says so. The
  library's `fputs` asks the system once for a text and tells nothing of the answer, so `pa68c -o FILE` on a full
  device ended with the status 0 and not a word, and so did the neutralizer and the restyle tool, which had the
  line for the case and never came to it; and a write that the system took in pieces or interrupted left a part
  of the text, status 0. Every text file of a tool goes through the module now, which goes on until the text is
  whole and says, with the system's error number, when the system does not take it: the compiler and
  `pa68restyle` end with the status 2 and `cannot write FILE`, `pa68neutralize` with its 1 (`doc/options.md`,
  "The status a tool ends with"), on a full device and under the system's limit on the size of a file alike (the
  signal that the system sends with that limit is not taken while the text is written, so a tool under a plain
  `ulimit -f` names the file too). So do the compilers that PA/68 builds, whose runtime says at the write or at
  the close of the file what the system did not take: stage 0 and stage 1 of one source agree there (not under a
  plain `ulimit -f`, where a program of PA/68 ends by the signal: the roadmap). The wrappers follow: `pa68nc` and
  `pa68cc` end with the compiler's 2 and its line, where they ended with 1 and what an assembler or a linker says
  to a part of a text, `pa68nrun` and `pa68crun` with 2 where they said 3, the status of a program that is
  refused. And a program under the reference interpreter learns what it learns under the compiled engines: the
  close of a file made through the layer of GNU names yields -1 and `errno` is the system's number where the file
  could not be written (`doc/transput.md`, "When the lines are written"; `tests/run/device_full.a68` on every
  engine). `tests/tools/cannotwrite-check.py` (in `make check-limits`) tries every such tool on a device that
  takes nothing and under the limit, of nothing and of sixteen bytes, with its signal in force and ignored, a
  text with characters beyond ASCII among them, and every command once more where the text can be written; with a
  shim before the C library (`tests/native/shapewrites.c`) a write that takes a thousand bytes a call, an
  interrupted one, a device that fills, a write that fails once, a block that cannot grow, and the four wrappers;
  and in `make check-fp-stage1` the compiler that PA/68 built, the write that fails once among its cases (the
  runtime says so at that write and has nothing left to say at the close). The tools before X99 fail 49 of its 61
  runs. `tests/native/wholefile_test.c` asks the C block directly what no tool can show (a value that is no
  character, what has become of the signal behind a write). What a tool writes to the standard output is the
  library's still (the roadmap).

  Beside it, a native compilation of one line needed more than 8 MiB of stack (the text stood in local rows on
  its way to the file), which the tool gives itself since X91 where it may; under a hard limit of 8 MiB it
  faulted, and compiles now (it needs between 4 and 6).

  What a compilation still asks is in the roadmap ("What X99 leaves"): the largest part is the linked program and
  the results of the passes, given as values to every pass.
- What the front end's lookups cost as a program grows (X173). The parser, the mode pass, the identification and the
  coercer answered their questions by scans of every entry of the compilation, the standard prelude's included: the
  indicants of a bold word for every range around it, the mode declarations of an indication likewise, every two
  indicants for a word declared twice in a range, every mode at every interning, every key of a round of the mode
  equivalence, the marks of every mode before each test of well-formedness, every declaration in force for a formula's
  operator or an identifier, every carrier for a balance. They follow chains of their key now, kept in the order of
  the tables, so that a walk meets the entries the scan met, in the order it met them, and makes the scan's tests: the
  answers are the same, and every pass's dump is byte for byte what it was over the corpora, the tests, generated
  programs, their mutants and broken texts, and so are the compiler's own texts. The key is what one lookup asks: a
  bold word's indicants and an indication's mode declarations are chained by the pair of the symbol and the range (by
  the symbol alone, a word declared in many sibling ranges cost more than the scan). A chain whose key could change
  while the table changes is keyed by what does not: the interning's chains hold a mode's head (a union's without its
  number of children, which changes as unions are flattened) and its fields' selectors during the mode pass, and the
  canonical modes of all its children as well behind it, when no canonical mode changes any more (with the first
  child's alone, every routine whose first parameter is an `INT` lay in one chain); `refine`'s keys are hashed by
  their parts, every field's selector among them, not by their text (the bootstrap stage would copy the text to read
  it, a tenth of a megabyte more of every compilation). Which keys share a chain of a hash decides nothing, for a walk
  tests the key of every entry. In the text the bootstrap compiler compiles, a variable declared in the body of a loop
  costs a frame's worth of stack at every turn until the routine returns: a walk's place is declared before its loop.

  Times of the front end's work as the bootstrap stage and stage 1 do it (user and system seconds, the least of five
  runs (three for the compiler on itself), the range over placements of the tools' text: X173's table in its commit
  message): a program of one line at stage 0 29 to 31 % faster through C (0.26 s to 0.18 s) and 22 % natively; the
  reference interpreter on it 35 to 36 % at stage 0 and 52 to 54 % at stage 1; the compiler on itself 23 to 27 % at
  stage 0 (6.40 s to 4.84 s) and 34 to 36 % at stage 1 (12.64 s to 8.20 s); a program with eight modules found 20 % at
  stage 0 and 37 to 38 % at stage 1; the sessions on twelve inputs, which compile the whole session for every input,
  21 to 32 % interpreting and 19 to 26 % compiled.

  `tests/tools/lookupcost-check.py` (in `make check-limits`) keeps it so. It generates programs of eight shapes
  (operators with their priorities and formulas deep in ranges, balances in operands, structures that refer to
  themselves, routines of distinct modes, a mode, a priority and an operator declared and applied in each of many
  sibling ranges, a local mode of one name in each of many routines, routines whose first parameter is one mode, at 3
  000 and at 12 000 lines; an identifier applied deep inside again and again, at 12 000 and 48 000: the walks of the
  identification met the standard prelude's declarations too, which hide the square until the program's own are many
  more) and runs the front end of the bootstrap stage on them: beyond the time of a program of one line, four times
  the text must take less than eight times the time and a fifth of a second (a scan grows sixteen times, a chain
  four). The build before X173 fails all eight, with ratios of 8.6 to 12.2. Since X180 each shape is measured in five
  rounds, the program of one line, the small text and the large one in turn, the differences formed within a round and
  the bound applied to their medians: a baseline measured once at the start had read twice its time under a
  validation's lanes and failed two runs that passed alone. Release 0.3.0's build (before X173) fails all eight shapes
  so too, with ratios of 9.1 to 12.0; main's reads 4.0 to 4.6.
- A check that bounds a time compares runs that see one load. Since X185 every such check of the tree forms its figure
  within a round (the runs it compares one after the other, the order turned every round where there are two
  programs) and bounds the median of that figure over the rounds: `constcost`, `blankcost` (the ratios of one run of
  its program), `piccost`, `watchcost`, `vecsitescost`, `mapcost` (the setup's time of the round taken off),
  `startcost` (a start against the C program's start of the same turn), `rowpass` (the turns of one run) and
  `schedscale` (the excess of a round over three times the driver's time), as `listcost` (X182), `lookupcost` (X180),
  `readycost` and `simdcost` did before. The least time of either side, taken at other moments, moved with a
  validation's lanes beside the check and not the other: `constcost` read 1.43 against its bound of 1.25 under load
  and 0.99 to 1.09 alone. Page faults, resident sets and counts are not times and stay as they are. Not changed:
  `septime` (on demand under the heavy lock; its rule is the least over a grid of placements, pinned to a processor on
  purpose), the time limits of `realcost`, `putcost` and `getcost`, and `sessionwait`'s processor time of two sessions.
  `plan/scratch/x185/defects_x185.py` puts the cost each of them names back into a copy and shows that both forms fail
  (`vecsites_old.sh` runs `vecsitescost` against the build its docstring names).
- A resident set that a check reads from the system (`wait4`, `getrusage`: the largest resident set) is the system's
  count, kept per processor in batches of 256 pages and read without what has not been carried over yet: short by up
  to a megabyte for every processor the program's threads touched pages on, so short by tens of megabytes with many
  threads or with one thread that moves, and the more the quieter the machine (`doc/native.md`, "Where the heap's
  memory comes from"); `/proc`'s VmHWM is short as well once anything is given back; and a program that a Python
  helper starts reads at least the helper's own resident set (about 11 MB).  `heapcost-check`'s program of 128 workers
  read 11 to 45 MB where it had 55 to 67 MB resident and failed three validations beside other heavy runs.  Since X240
  the collector counts its arenas' pages itself (`PA68_GC=resident`), and what a check holds to that count does not
  depend on the schedule: `tests/native/workers.c`'s threads make, drop and make again blocks of every class around
  collections at a barrier, and the count must be the pages under them, page for page.  A count that follows a
  program's schedule (what is live at a collection) is bounded only by what no schedule can bring a correct build to:
  the program of 128 workers keeps such a bound and a floor.  The check's other programs have one thread or four (the
  tasks at four workers move by six megabytes, 26 to 32 against 64), and the other checks that read the system's count
  (`toolcost`, `listcost`,
  the helper `cost.py` of `realcost`, `lendcost`, `getcost`) run programs of one thread: under load they read a few
  megabytes short, never long.  Page faults are counted per thread, exactly.
- The checks run under that limit, and a user's shell gives 8 MiB: what holds under the first says nothing about
  the second. The compiled session, the second line the README shows a reader, ended with `the stack is
  exhausted` before its first input from the day its prelude needed more than 8 MiB (64 MiB when the owner
  reported it on 2026-11-18), and the compiler alone faulted on native text; no check saw either. `make
  check-limits` therefore runs the tools as a user starts them, under a soft limit of 8 MiB
  (`tests/tools/byhand-check.py`): the rule on a program linked with the object
  (`tests/native/ownstack_test.c`: the limit named, a hard limit below it, a limit set in place, a gigabyte of
  stack from the limit of a shell with the address space not randomised, where a limit raised in place ends at
  128 MiB for certain, the arguments kept), the object among the symbols of every program of the
  stage and of the programs of stage 1 that an installation ships (whose parser recurses on the machine stack: the
  interpreter of stage 1 parses brackets nested a thousand deep under that limit, D108), the compiler alone, and the lines of the README's first program as they stand there, in their order.
  A new program of the bootstrap stage goes into `PROGRAMS` and has the object from there; a line a reader is
  told to type goes into that block of the README, or into the check. Under a stack limit the C library gives a thread that names no stack size the whole limit as its
  stack: the pools of the check tools give their threads 4 MiB, the runtime's workers have always named their size.
- An allocation without an end is ended by a watcher in the check tools, which goes by the memory in use
  (`tests/tools/limited.py`). The system's own data limit cannot be a default: it counts address space, and a program
  of the parallel runtime reserves 1.25 GiB of it for every worker (160 GiB at 128 workers; `PA68_DATA_KB` sets one
  for a run that wants it). A tool that imports `limited` has a thread that looks five times a second at every
  program the tool has started (a child of the tool with everything below it, and what such a program left behind
  in its session), adds up the resident memory of its processes and ends the program, with everything below it,
  - when it holds more than the limit for one program: `PA68_CHECK_MEM_GIB`, 64 unless set (the largest programs
    of the checks: a session of the interactive engine, which reached 23 GiB before X99, and the stage-0 compiler
    on the compiler, about 6.9 GiB since X99, 18 before it, 34 before X79), 0 for no limit;
  - when it is the largest program running and the memory left has fallen below the reserve: `PA68_CHECK_RESERVE_GIB`,
    a sixteenth of the memory unless set, 0 for none. The next largest follows until the reserve is whole again; a
    program below 256 MiB is never ended for the reserve. "The memory" is the machine's (`MemAvailable`), or that
    of the tightest control group around the tool when one has a limit (a container, `systemd-run -p MemoryMax=`).
    Below twice the reserve the watcher looks twenty times a second.
  A program that was ended is named on the standard error with its size and the rule. `run-check.py`,
  `diff-check.py`, `fuzz-check.py` and the tools that use `run_limited` report it as the outcome `memory`; a tool
  that started it some other way sees it killed, and that tool ends with a failure whatever it concluded. A tool
  that starts whole checks (`matrix.py`) has no watcher: to it a check with all its programs would be one program.
  `PA68_CHECK_MEM_VERBOSE=1` lists the largest programs a tool saw. What the watcher does not see: the files a
  program writes into a temporary directory that is memory (they lower what is left, so the reserve rule acts,
  on whatever program is largest), and the compilers a recipe starts itself (the stage-1 builds).
- `make check-writes` (`tests/tools/writes-check.py`) looks at compiled programs from outside, natively and through
  C: how often a program asks the system to write (two writes for 20 000 lines into a pipe, one a line on a
  pseudo-terminal and with `PA68_OUT_LINES=1`, counted by `tests/native/countwrites.c` loaded before the C
  library), in what order three descriptors of one pipe written by turns come, and that a line written to a pipe
  of the tool is there before the program waits for the answer (`doc/transput.md`, "When the lines are written").
  And (X213, `tests/tools/mended-check.py`) the end of a stream asked of its descriptor again behind a routine for the
  logical end that yields true: a named pipe written again and a terminal typed on while the routine runs are read
  on, and where nothing came the program fails with `F-event-not-mended`, on every engine.
- Where the heap's memory comes from (X97: no output shows whether a block's memory was fresh from the system,
  freed by a collection, given up by a span of another kind, or given back to the system and taken again).
  `tests/native/fresh_test.c` (in `check-native`: as it is, as `fresh_test rule`, as `fresh_test pieces`, and with
  `PA68_GC=poison`) asks the system layer alone: the page faults of memory that nobody touches and of memory
  that is touched when it is handed out; a model of blocks of every class and size in one thread and in eight,
  every new block zero as far as it was asked for, every block in use compared with the pattern written into
  it, what was dropped free, the heap's account exact; what the system does not take back (the test has the
  `madvise` the collector calls and refuses it; pages locked in rows): nothing of it is handed out uncleared;
  and the rules of giving memory back, step by step against the rules written a second time. The stress runs of
  the check fill what a collection frees and what it gives back, and check the collector's account of its free
  memory (`PA68_GC=stress,poison`; `tests/gc/reused.a68` makes rows of six sizes lie where rows of other sizes
  lay and reads them before it writes them; `tests/gc/locked.a68` has a C function lock pages of rows that are
  dropped, and reads the rows made where they lay), and `tests/tools/heapcost-check.py` (in `check-gc`) proves the
  collector's own count of its arenas' resident pages (`tests/native/resident.c`), holds 128 threads at the
  collector's interface to the pages under what they made (`tests/native/workers.c`), and bounds the page faults and
  the largest resident set of five programs (of the one with 128 workers the collector's count, against what no
  schedule brings a correct build to: X240, above) and the resident set of six shapes of free storage in pieces
  (`doc/native.md`, "Where the heap's memory comes from").
- The level of the build's C and the blanks of a new row (X170d: neither shows in an output).
  `tests/tools/optlevel-check.py` (in `check-native`) reads the debugging information of every unit the C compiler
  made for the runtime, the stage-0 tools and a program of the C path and wants `-O2` (its self-test refuses an
  object at `-O1`); `tests/tools/blankcost-check.py` (in `check-native`) bounds making a local row of characters,
  and one of structures of a number and a character, against a row of integers natively (3.0 and 12.0 times;
  the build before took 51 and 169); `tests/run/blank_rows.a68` asks every character of every element
  at the lengths 0 to 70 and 4095 to 4097, and that elements with rows inside have rows of their own.
- Rows that cannot be had, and rows without elements whose bounds lie far apart (X86: a dimension of more elements
  than the integers count; a trim whose upper bound is no integer; elements of 2^47 bytes or more; and no number of
  elements formed as `u - l + 1` without a comparison: sizes, bounds and such differences used to wrap).
  `tests/native/rows_test.c` (in `check-native`) asks the rules nearly three million questions against a model in
  integers of 128 bits (the question as the makers ask it and the exact way alone, the bounds of trims, loop counts,
  texts, widths) and the heap's allocators for blocks at the end of the integers; `tests/native/ds_test.c` the
  data stack's. `tests/tools/rows-check.py` (in `check-limits`) runs four programs with their tables on six
  engines: `tests/rows/beyond.a68`, a case for every maker that takes bounds or a count from the program (the
  failure at its position, the last row that passes the rules, rows that can be had with bounds as far out);
  `tests/rows/trims.a68`, every form of a trimscript of rows of one to three dimensions, as names and as values;
  `tests/rows/ends.a68`, rows of three elements that end at `max int` or begin at the least integer (and at the ends
  of 32 bits) walked whole: the fields of their elements in every dimension, assignations, loops, displays,
  parameters, trims, bytes packed from such a text; and `tests/rows/flat.a68`, rows without elements from `max int` down to `- max int`, to the least integer, from
  1 to the least integer (and the same at the ends of the first-stage engine's 32 bits) through what programs do
  to rows: counts, assignations to equal and to other bounds, flexible names and ghost elements, the text
  operators, transput (also a list that such a row is spliced into), loops, parameters, fields, displays, trims,
  bytes packed from such a text, a file associated with it; that table runs a second time on the native engines
  under the collector's stress mode. The table of the trims comes from `tests/tools/trims-gen.py`, a
  generator with a model in exact integers: rows and trimscripts around the row's bounds, the ends of the
  integers and of the first-stage engine's 32 bits, filled by quota for every form and every boundary; `--verify`
  (in the check) says where a table is not what the model says, and `make fuzz-trims SEED=n COUNT=n` runs cases
  drawn without quotas. What a line must do is worked out from the rules, never taken from an engine; nothing
  large is ever made, and every run has a data limit and the watcher's. A reference interpreter of a later stage
  is given with `--reference`, never as a runner: it would try to make the rows that pass the rules.
  `tests/tools/lengths-check.py` (in `check-limits`, with a self-test) reads the texts of `rt/core`, `rt/prelude`
  and `rt/lib` and refuses a difference `UPB x - LWB x`, and a slice that trims a whole row (`x[@ d]`, `x[:]`,
  `x[LWB x : UPB x]`: of a row without elements whose bounds lie far apart no such trim can be had), that neither
  stands behind its own comparison on the line nor is named in `tests/tools/lengths-allow.txt` with the reason why
  the bounds of that row are known (eight lines). A trim between bounds that are expressions cannot be told from
  its text: that is what the tables are for. The library's routines are given such rows in
  `tests/lib/flat_rows.a68` (every engine, the bounds at the ends of 32 bits) and
  `tests/lib/compiled/flat_rows.a68` (the same text at the ends of the integers), under the overflow check, and C
  functions in `tests/ffi/flat.a68` and `flat_far.a68` (the count they are lent is none) and in
  `tests/ffi/ends.a68` and `ends_far.a68` (rows of truth values that end at `max int`, lent by their names).
- `make check-limits` runs a recursion without an end under a small stack and an allocation without an end under a
  small data limit, with one worker, on every engine: each must end by itself, and on the engines with the runtime
  (the compiled ones and the interactive engine), and for the recursions on the reference interpreter (its depth of
  calls, X188), with the failure `resource exhaustion`, status 71, after what the
  program had printed and with the text that lies beside the program (`FILE.diag`). The same holds for a recursion
  inside a parallel constituent, whose failure names the constituent's stack, and inside the units of a `DPAR` with
  four workers (a constituent's stack and a worker's have a guard below them; the handler of the fault runs on a
  stack of its own), and for memory the system refuses to the system layer itself (`tests/native/exhaust_test.c`:
  the copy of a file name of 2 GiB under a data limit of 512 MiB; the collector's tables meet a refusal only by
  chance), and for frames larger than the guard below a stack in all three places (a routine's frame, the units of a
  `DPAR`, a constituent). `tests/tools/stackend-check.py` holds where a stack ends (X203): a fault in the guard of
  the stack in use is the end, a protected page above the stack pointer and above the main thread's stack is the
  system's fault, a mapping just below the main thread's stack moves its end (`tests/native/stackend_test.c`); and
  the native text of three programs with frames, task frames and stack arguments of 2 MiB lowers the stack pointer
  by no more than 64 KiB at a step, larger areas page by page from the top down, and ends with the failure under 32
  stack limits a quarter mebibyte apart (an unprobed frame ends with the system's fault under some of them). Where
  the end of a stack in a task is the task's failure (X203b), the unit test recovers in every case that may unwind
  and ends the program in every case that may not; it holds the runtime's room from both sides (a poll, an `AWAIT`,
  a group, a loop just inside it is the end, a poll beyond it on the main thread is none), where the main thread's
  stack truly ends (also with a mapping within the kernel's gap below it), the park of a call given back by its own
  thread's landing and by no other, and that the program's end from the handler allocates nothing. The programs of
  `tests/stackend` run under a stack of 128 MiB on the reference interpreter and on the compiled engines at 1, 4 and
  128 workers (a recursion through `DPAR` clauses to its end, whose path is written cut, at one), one under the
  collector's stress mode, with the pool's report asked whether a worker ran the lost future to its end. It
  tries the watcher on programs that
  hold memory (one over its limit with the memory held below a shell; one under it; three with the reserve 250 MiB
  short, of which the largest must go and the others stay; a tool whose program was ended must fail; a program
  whose first process ends and leaves the holder behind) and then on the allocation without an end, with four
  workers and no data limit, on every engine: each is ended at 2 GiB in use within seconds. It also checks that
  every tool that starts programs imports the watcher.
- A program in an allow list is run and its verdict ignored; a line that begins with `!` names one that is not run at
  all, because it does not end here in any useful time (two of GCC's: 10^8 allocating iterations, a count to
  `max int`). The summary line counts them.
- The corpus sweeps of the front-end tools and the engine runs take `--jobs` (`CHECK_JOBS`, 32): one process a file,
  failures reported in the order of the file names. The generators of a check run 24 programs at a time, and
  the session transcripts six (`repl-check.py --jobs`: a session compiles everything again for every input, so a
  transcript of twenty inputs takes ten seconds and, at the first stage, up to 11 GiB, 17 before X99; one after the
  other the 44 transcripts were a quarter of the whole check). A fixpoint compiles `FIXPOINT_JOBS` sources at once
  (5; each is six compiles, the largest about 6.9 GiB, 18 before X99), and each of its six compiles must
  succeed: two dumps that fail alike are not equal dumps.
- The list of the compiler's modules is the Makefile's `ALL_MODULES` (`make print-modules`); no tool keeps a copy.

## Generated programs (`tests/tools/a68gen.py`, `tests/tools/fuzz-check.py`)

The generator writes Report-profile programs nobody wrote: a grammar walk with a symbol table, so that every program
is well-formed and well-typed, and with bounds everywhere, so that it terminates and fails on no oracle: loops run a
few times, divisions and indices are guarded by brief conditionals, integers are wrapped into a small range by a
`wrap` routine the program declares and products are formed from reduced operands (nothing reaches 2^31: GNU Algol
68's `INT` is 32 bits), reals are clamped to 1.0e6 (`clamp`). The programs use declarations of every plain mode, rows
with static bounds and `FLEX` rows, structures, a union with conformity clauses, recursive functions, procedures with
reference and routine parameters, routine variables, both forms of the choice clauses, loops, nested serial clauses,
and the operators and standard functions with the Report's identification and coercions. Output goes through one
declared procedure, `show`, and only in forms every oracle prints alike (`whole (i, 0)`, `fixed (x, 0, 6)`, characters,
strings, `T`/`F`); the alternatives of a case clause are enclosed clauses, as the Report asks (RR 9.4.1.c). (X220d)
Every ELIF and OUSE part declares in its enquiry a priority and an operator `UPON` and a mode `NUM` that the program's
prologue declares otherwise, and applies them in the part behind, with a brief clause whose `|:` enquiry declares them
again: what such an enquiry declares is seen by the parser in the parts behind it (RR 3.4.1.b, c, l).  The shape
draws nothing (a seed's programs keep their other text); before X220d 6 of 10 programs of seed 7101 disagreed with
Genie.

Profiles: `report` (Genie and the PA/68 engines), `ga68` (output through `puts`, no reals: GNU Algol 68 has no Report
transput and its `REAL` is binary32), `pa68` (adds `LONG INT`, `BITS` and the elementary functions: the PA/68 engines
among themselves). `a68gen.py --seed N [--profile P] [--size N]` prints one program. The `ga68` profile makes no
routine that yields a routine text (X137): GNU Algol 68 makes such a text a nested function behind a trampoline on its
maker's stack, and its executables died by a signal (with the generator before X137, 2 of the 30 programs of seed 7,
each with such a maker; reduced and with the routine declared directly, they run). With it, none of 1290 programs of
eight seeds, at sizes 12 and 20, faults (V12).

The harness runs programs `seed * 1000 + k` for `k` below the count on every engine given (`--engine NAME=COMMAND`,
with environment settings in front: `env PA68_WORKERS=4 ...`), on Genie (`--a68g PATH`) and on GNU Algol 68
(`--ga68`, with the `ga68` profile), and compares the standard output and whether the exit status was zero. A
disagreement is kept in the `--out` directory as the program and every engine's output, reduced first when `--reduce`
is given: lines are dropped while the disagreement persists (every generated serial clause ends in `SKIP`, so dropping a
statement keeps the program well-formed; dropping a declaration makes every engine reject it, which the reducer does
not accept). A program every engine rejects or fails is a generator bug and is reported as invalid. `--only K`
regenerates one program.

`make check-fuzz` runs a fixed seed over E1, E2, E3, E3 with `--opt` and Genie when the cache has it; `make fuzz
SEED=n COUNT=n PROFILE=report|ga68|pa68 SIZE=n` runs every engine, both optimisation settings, the JIT and 4 and 128
workers (`report` adds Genie, `ga68` adds GNU Algol 68). Results go to `build/fuzz/`.

Triage: a disagreement between the PA/68 engines is a bug in one of them (E1 is the authority unless it is the one
that is wrong against the Report); a disagreement with an oracle is read against the Report first, then against the
known differences (`doc/transput.md` for Genie; GNU Algol 68's integer width and lack of transput are avoided by
construction), and what remains is a bug on one side, reported upstream when it is theirs.

## Generated calls of C functions (`tests/tools/ffi-gen.py`)

A calling convention is not tested by the shapes its author thinks of. For every seed the generator writes a small C
library of functions with random signatures, a PA/68 program that declares them as holes (`NEST C`) and calls them,
and a C program that makes the same calls on storage of the same shape and prints the same lines; the C program's
output is what every engine must print (the reference interpreter, the C backend, the native backend and the
interactive engine, the first three with the optimiser too, the native backend also under the collector's stress
mode, and under it at four workers with and without the optimiser). Every program makes two futures that allocate
before its calls and awaits them behind: with more than one worker threads run and collect beside the functions,
of which every second without `PURE` is marked `BLOCKING`. The programs of odd seeds make their calls in a
constituent of a parallel clause beside one that ends at once: there a marked function is called on a helper
thread (the reference interpreter starts it on one), with every shape of signature. Generated: every scalar mode as a parameter and as the result, up to fourteen parameters, so that every class
runs out of registers in every order; names of scalars (variables, elements of rows, the nil name, one name twice, an
element of a row that the same call lends), which the function reads and writes; rows by value and behind names,
whole and trimmed, of every length from none; structures of one to six fields, one inside another, weighted so
that every way the convention has occurs in several of sixty programs (one and two integer registers, one and two
real ones, one of each in either order, a lone long double, memory at an alignment of eight and of sixteen, the
registers running out at a structure), by value as parameters and as results, behind names, as the structures of
a row through a name of the first with their number, and with them a name of one field or the row of one field
out of the same storage; objects of the C library, a scalar or a structure each, which its functions fold into
their checksums and change, and which the program reads as values, assigns through their names (a field of a
structure too) and gives by name to functions that reach the same object by themselves; calls of the hole's
identifier and through a routine variable, at the outer level and inside a routine some levels down a recursion. Each function folds everything it is given
into a checksum, writes what it may write, and yields a value of its result's type that shows the type's sign and
width.

`make check-ffi` runs 24 seeds, a validation 60 (`make fuzz-ffi SEED=n COUNT=n`, beside the fixpoints), the nightly
matrix as many as it generates programs of a profile. A disagreement keeps its three texts and the library under
`build/fuzz/ffi/`. The generator was written after an independent review found, with a generator of its own, a
sixteen-byte argument misplaced on the stack after an odd number of stack words (`CHANGELOG.md`, X52). With that
defect put back it finds it in 17 of 60 programs; it also finds, put back one at a time in copies of the tree, a
stride passed in bytes (41 of 60), a row's offset left out (7), a name passed as the two words it is (55), operands
on the machine stack read at the wrong place (53), the reference interpreter's names and rows not taken back (48,
42), its long double result read as a double (13) and its order of lending (4, once the generator made a strict
trim behind a name with a name of one of its row's elements a frequent shape: it had occurred once in sixty
programs). With nothing put back it finds nothing. An engine gets 120 seconds for a program: a defect can make a
C function loop over what is no count.

With structures (F4) it was proven again, ten defects put one at a time into copies of the tree and the generator
alone as the check: the native backend's old pair of result registers (found in 15 of 60 programs), a structure
that is one long double returned in memory (8), the reference interpreter lending a field before the structure
of that one field (3), giving a field row the stride one (21), not finding a field in a lent structure (33),
handing a structure over as aligned at eight (12), not lending the row around a name of a structure (33), and the
generic caller laying a structure aligned at sixteen word by word (12) and reading mixed results out of the wrong
pair of registers (11 and 5). Before that the shapes were counted: the first weights had not made a structure of
one long double a result once in sixty programs.

With objects (F5), seven defects of the same kind: the native backend reading eight bytes of an object whatever
its size (15 of 60), the reference interpreter not writing its objects before a call (43), not reading them back
after it (49), lending storage for a name of an object where the object's own address belongs (14), not noting
the cells inside a structure (31) or noting them at the object's address (25), and yielding an object's own cells
for its value (10). The last was not found at first: no generated program looked at a value again after the
object had changed. A value read before a call is shown again after it now.

## Generated programs with modules (`tests/tools/mod-gen.py`)

The module facility is one implementation for all engines down to the lowering: the engines agree with each other
whatever the front end decides. So these programs are not compared engine with engine. Every generated program is a
tree, and the tool has a second, small implementation of Companion M for such trees (which module a call names, by
the ranges; what an access clause invokes, heads first and nothing twice in a nest; storage for every invocation,
elaborated in the environ of the declaration; postludes in inverse order when the enclosed clause has yielded and
not after a jump; `fin`, `stop` and `PR stop: revoke PR`). What that model prints is the expectation, for the
reference interpreter as for the compiled engines.

A program declares modules in the program, in routines (also ones that call themselves), in loops, in the preludes
of other modules and in the enclosed clauses of access clauses; with heads that call modules of the same range, of
the ranges around and of packets, with and without `PUB`; with variables, constants, strings and routines, preludes
that print and postludes; every second module declared in a prelude is publicized (`PUB MODULE`) and accessed by
the accessors of the module around it; and it accesses them wherever it likes, also textually before the declaration (where such an
access is elaborated before the definition the model ends the program, as the engines do: X153; at that call, behind the
modules the clause invokes before it: X220b) and in the
constituents of parallel clauses. Texts jump out of access clauses, to `fin` and to `stop`. A module of a range may
hide a packet's module of its indication. Every third program has packet modules of its own with modules in their
preludes, every third parallel clauses whose constituents jump.

`make check-modgen` runs 60 programs on the reference interpreter, both compiled engines, the optimised native one
and the interactive engine; `make fuzz-mod SEED=n COUNT=n` more, a validation 120. The generator and the model were
written by the independent review of the slice that brought module declarations into ranges (M2d-1), which found
four of its seven defects with them, each in about a twentieth of the programs; the last line of a run counts what
the programs held (modules declared in ranges, invocations in the model, jumps that left invocations). The tool
alone, with the 60 programs of the check, was run against the 45 defects planted for that slice and its review:
25 make programs disagree with the model (one to all 60 of them), the other 20 need what is not generated:
module declarations in enquiry clauses, modes and operators that a module publicizes, a module's text that
accesses a packet module of its own name, cycles and everything else that must be refused, sessions, deterministic
bodies, semaphores. The tests of `tests/mod` have those.

Two programs in five (V12) have shapes the first generator did not make, made by a second random stream in place of
a statement or an expression the first stream made, with names, clause numbers and module numbers of their own, so
that a program without them is the text it was: module declarations in the enquiry clauses of conditional, brief and
case clauses and in the WHILE parts of loops, whose parts are given an access clause of such a module (RR 3.4.1, 3.5.1:
the parts lie in the enquiry's range, the DO part in the WHILE part's, the FROM part outside) and whose FROM part
accesses a module of an indication that the WHILE part declares again; and routines of the packets whose texts
access the packet itself (Companion M 3.5), called where the first stream called another routine of the packet. Of
every program the tool writes the texts that must be refused, and the reference interpreter must refuse each with
its code: a head of a module that calls a module of its range whose head is given a call of it (`E-MOD-8`; a head
that calls its own module closes no cycle, 3.4 (3)), a mode indication, an operator or a priority declared where an
access clause names a module of that bold word (`E-MOD-19`), a publicized identifier added to one of two modules of
one revelation (`E-MOD-3`), and an identifier that the enclosed clause of an access clause does not see (`E-ID-2`,
of four kinds: not publicized, publicized by a module a head calls without `PUB`, of a module inside an accessed one,
of a module not accessed; the review of M2d-1 wrote them as `gen_neg.py`), a declaration at the head of a module's
postlude (`E-MOD-6`, X220a) or a label there, and a label or a completer at the end of its prelude (`E-SYN-54`,
Foundation §4.10; X220f).

A candidate that the model cannot finish is left out and the next one drawn: one beyond the model's count of
steps, and one whose interpretation goes deeper than the interpreter the model runs in (a routine that calls
itself through access clauses takes four or five frames a step). The second came before the first for program
32 of seed 2561 and ended the tool in a validation, in both generators once each (V8, V10): `--model-only` makes
the programs of a seed and runs their model without an engine, three seconds for 120, and `make check-modgen`
does so for that seed.

The second kind (`--kind publicized`; the generator, renderer and model are `tests/tools/modpub.py`) is for what a
module publicizes. A module declares modules in its prelude, to four levels, most of them publicized (`PUB
MODULE`), many under an indication that a module of a range around or another publicized module has too. Modules
publicize identifiers and modes: structures of two fields in one order or the other, so that a mode taken from the
wrong module shows in a value. In half the programs (V12, a second random stream as in the first kind) modules
publicize an operator with its priority under a bold word of their own, serial clauses declare an operator and a
priority of such a word, which a revelation inside hides, and formulas `(x OP l + r)` apply them, so that the value
shows which declaration and which priority were taken (the parser needs the priority before it can parse: that is
the identification of the tokens). Heads call siblings, the module around and publicized modules, with and without
`PUB`; access clauses call what is seen where they stand, in one revelation or a chain of two, around a closed
clause, a loop or a choice, also textually before the declaration (ending the program where it is elaborated before the definition,
X153, at that call: X220b).  A program is chosen by what its model had where it would have ended before X220b (at the
first clause whose calls, all tested before anything was invoked, would have failed), so that a seed keeps its
programs, all but a few: 3 of the 13 080 programs of 218 seeds of both kinds (of the ranges kind 34/35, 3129/33, 3133/12),
whose old candidate now runs out of its step budget in the preludes invoked before the failing module and gives way
to another. A module declared in another module's prelude ends its prelude, with no draw, with a routine whose only text is an
access clause of a module declared outside it whose head calls a module of another module's prelude that the module
takes from whoever invokes it, and a statement that calls the routine; and the program's top block ends with a clause
that invokes the first such module through the module around it (`ACCESS O ACCESS m`), so that its routine runs (a
program is taken or not as it was without that clause). X208: one program in 120 of seed 3021 had the shape by
chance, and every engine refused it with `E-IR-7`; written so, 131 of 240 programs of seeds 3021 and 5001 have such
a routine, 51 run one, and the build before refuses 4; of check-modgen's 60 programs of seed 1, 16 run one and the
build before refuses 2. A program has one or two packets of its own,
found by their names; every second program is given them. Where a program has a publicized module of an
indication of its own that is called through a revelation, the program is written once more without that `PUB`,
and the reference interpreter must refuse that text (`E-MOD-2` for a module of that declaration); and where a
program declares a module in a block of its own text, outside every module (every program of the check does), it
is written once more with `PUB` before that declaration, which the reference interpreter must refuse with
`E-MOD-7`: nothing is publicized there (X118; the build before X116 takes all 60 such texts of the check). This
generator
and its model were written by the independent review of M2d-2 for that slice's defects; with the loops standing
bare it also meets the old defect that X72 corrected, in three programs of 240. Since V12 a program is also written
with a clash in one revelation (an identifier, a mode, a module or an operator publicized by both modules: `E-MOD-3`;
a module only where the revelation still names the two modules: a call of its indication that sees the new module
names it, and where what the revelation names depends on such a call, it may name other modules and reveal no clash,
X218),
with the priority of an operator that a formula applies through a revelation not publicized (`E-SYN-30`), and with a
cycle of two heads of one frame (`E-MOD-8`), and (X220a) with a declaration at the head of a module's postlude
(`E-MOD-6`) and (X220f) with a label or a completer at the end of its prelude (`E-SYN-54`).

`make check-modgen` runs 60 programs of each kind, a validation 120 of each. What the tool reaches by itself was
measured with the 60 programs of the check against the defects planted for the module slices whose places are
still in the sources (V12, the generator alone as the judge, seed 1: 60 programs of each kind with their texts that must
be refused, and 240 lifetime programs, below): 96 of 142, where the generators before V12 reach 70, and none that
those reach is missed; two more are told by the build itself. By slice: of M2d-1 and its review 34 of 40 (before, 24),
of M2d-2 31 of 35 (27), of M2c-2 21 of 42 (18), of X116 2 of 5 (1), of X136 8 of 12 (none), of X138 none of 8. The
texts that must be refused tell 61 of them, 16 of those alone. What is left needs what the generators do not make: a
jump into the prelude of a module that is done (X138), a module and a mode of one word revealed by two modules of one
revelation, a packet whose text begins with a pragmat, modes whose bounds a module on the stack hands on, semaphores
among constituents that invoke (the strands of the postludes), the refusals `E-MOD-14` and `E-IR-7`, sessions, `JIT`
and `GA68` accessed, a cost (the indicants of the skeleton taken at every step: `tests/mod/many_calls.a68`), and
decisions of the scope pass that no output shows. Two (a module inside a module that takes by parameter, a module
nothing invokes kept static) were told by one program of sixty in an earlier form of the shapes and are not now:
shapes that rare are not counted on. Nor do they make the shape of X220c: an operator that a revelation brings into a
parallel clause beside a priority of its own that the serial clause around declares (the second kind's serial clauses
declare an operator of a module's word, but such a clause around an access clause that reveals it is rare: no program
of 3000 that main's build ran otherwise); `tests/mod/access_parallel_reveals.a68` and `access_parallel_modules.a68`
hold it.

## Lifetimes of what modules declare (`tests/tools/mod-life.py`)

What a module declares lives as long as the invocation that made it (Companion M 3.4 (5)): the slices that put modules
on the stack (M2c-2) and into ranges (M2d-1) were reviewed with programs that take each such thing out of an access
clause in every way the reviewers thought of, and the tool holds those programs as the reviews wrote them (the tables
and the routines that write them are theirs, taken by `plan/scratch/v12/make_modlife.py` in the workspace; two
expectations were corrected: `fixed (0.5, 0, 2)` is `.50`, and three programs that store the name of the program's
variable into a heap name are leaks by D63). Two sets, each a cross product of what is taken with how: `ranges`, a
module declared in a range, 34 things (names, routines that apply them, texts that hold them, formats, rows of
routines, local names; routines that apply only what the range declares; values that need nothing) by 30 ways
(declarations, routines, choices, structures, parameters, variables, stores through routines, nested access clauses,
loops, other modules, recursion; out of the range by blocks, routines, loops, the heap, other modules), 1018
programs; `stack`, packet modules on the stack written beside each program, 466 programs (what belongs to an
invocation, plain values, values older than the invocation, by twelve ways). The judge is the reviews': a program
`leak_*` ends with status 1 and `F-scope` on every engine and never writes the line it would write with the value;
a program `plain_*` ends with status 0 on every engine with the reference interpreter's output, in which its wanted
line stands; no engine may die. The 34 programs of the way `behind` call a routine whose access clause invokes the
module before its definition is elaborated: since X153 (D80, the review's h63) each ends with status 1 and
`F-undefined-value` naming the module on every engine, whatever it takes out, and never writes that line.

`make check-modlife` runs 60 of the 1484 programs (chosen by the seed) on the reference interpreter, both compiled
engines, the optimised native one and the interactive engine; `make fuzz-modlife SEED=n COUNT=n` others (`COUNT=0`
every one, as the nightly does, also with the optimiser through C and under the collector's stress mode). On the
build before V12 every one of the 1484 passes on those seven configurations (with the judge of before X153 for
the 34 of `behind`). Of the 142 planted defects of the module
slices, 240 of the programs tell 26, three of them alone (a module on the stack whose range is taken for the run's, a
yield of an access clause that is not checked or not judged).

## Generated programs of parallel clauses (`tests/tools/par-gen.py`)

The Report leaves the interleaving of the constituents of a parallel clause open; PA/68's engines have one
discipline (one list of the live constituents of every nesting level in the order of their creation; the next one
able to run behind the one that ran, each until it halts at a `DOWN`, starts a clause of its own or ends), and it is
written twice: in the reference interpreter and in the runtime of the compiled engines (`rt/c/pa68par.c`). So one
implementation checks the other. A generated program is a parallel clause whose constituents print, raise and lower
three semaphores, count, loop, jump to labels of the clauses around them, stop the program and start parallel
clauses of their own, to three levels; it has no unbounded loop and jumps forward only, so it ends or comes to the
deadlock failure. What it prints, the failure with every halted constituent by path and position, and the status
must be the same on every engine.

`make check-par` runs 60 programs on the reference interpreter, both compiled engines, the optimised native one and
the interactive engine; `make fuzz-par SEED=n COUNT=n` more. It was written when the reference interpreter got the
compiled engines' discipline (it had run an inner clause to its end inside the constituent that started it): with
the old interpreter 112 of 300 programs differ (the order of what nested clauses print, a deadlock where an outer
constituent would have raised the semaphore, a `stop` in a constituent that did not stop the program), with the new
one none of 700 on three compiled variants. A third of the programs come to a deadlock, more than half have a
clause inside a clause, a third a jump.

## The MC ALGOL 68 Test Set (`tests/tools/mcts-check.py`, `tests/mcts/expect.txt`)

D. Grune's Revised MC ALGOL 68 Test Set (Mathematisch Centrum 1979, version 3.1) is 190 programs in 21 categories,
one file whose text marks the bold words so that every stropping can be made of it. It is available through
<https://www.algol68.org> ("The MC Revised ALGOL 68 Test Set" among the resources there). The file has no copyright
notice; it is not included in the repository all the same, and nothing of its text is: `make check-mcts` looks for the file beside
the prerequisite cache (`MCTS_SET=file` names another place) and checks nothing without it. The tool writes the
programs into the build directory in the upper style, by the rule in the file's head and with a blank where a bold
word ends before a small letter or a digit (a bold word of PA/68 goes on through them, manifest 4.2), and runs
each in a directory of its own on the reference engine and both compiled ones (`MCTS_ENGINES=` for more), with a
time limit and a limit on the memory in use.

What must happen is a table in the repository, a line a program: the outcome (`run`, `refuse` for a compile-time
error, `fail` with the class of the failure, `skip`), the hash of the output where somebody has judged the output
against what the program says of itself (`?` where nobody has yet: the engines must then agree), and the engines
known to do otherwise. A `known:` mark is an open defect: the check passes while the engine does what the mark
says and reports the mark when it does so no longer, so the table shrinks as the defects are corrected. The
outcomes come from a triage of every program against the Report (three reviewers, a third of the set each, every
finding reproduced with a program of our own before anything was changed; Algol 68 Genie as a second opinion that
decides nothing: `--genie`).

The first run (2026-11-12) and the triage found, and the series MC1 to MC6 corrected (`CHANGELOG.md`): a jump where a
value is required ended the native compiler; a clause that declares a priority only was taken as a local range and
the DO part of a loop was not placed in the environ of its WHILE part (storage released under names that lived
on); strings whose upper bound lies far below the lower one were not empty for the compiled engines' operators;
the reference interpreter called a deadlock what an outer constituent would have resolved, and ended itself on a
semaphore nobody gave a level, on `REPR` of a surrogate code and at bounds as far apart as integers can be; the
native engine wrote the truth value of a conformity test for `VOID` over the head of its frame; the optimiser left
the unite of an inlined void call without an operand. When the table was made, of 190 programs 120 ran, 45 were
refused at compile time and 21 failed as they must or as PA/68 has decided, 4 are not run (three write blanks until
the line of standard output ends, which a stream's line does not; one runs until the machine gives up); 26 lines
carried a `known:` mark (legal programs refused, wrong programs accepted, failures not found, and what the
first-stage reference engine cannot hold) and 29 outputs were not judged. The second series (MC7 to MC12) took
four marks out, the third (MC13, MC14) six more, the fourth (MC15 to MC18) one, and judged the 27 outputs nobody had, the fifth (MC19 to MC22) four, the sixth (MC23 to MC25) one, MC28 put right the two outputs that were judged wrong (`backspace` on the standard output), MC29 took the mark of the files on the stand back channel out and found, in the program that now runs, that a real read without a format was not correctly rounded, MC30 corrected that (`tests/tools/realread-check.py` in `make check-lib` compares the readers of reals with another implementation), and MC31 the writing of reals under a picture with an exponent frame, met in that slice's test (`tests/tools/realwrite-check.py`, likewise): the table is the current state (`grep -c known: tests/mcts/expect.txt`), the open ones are
listed in the ROADMAP.

## Bootstrap timings (2026-11-11, a 128-core box, other work running alongside)

| Step | Wall clock | Notes |
|---|---|---|
| stage 0: ga68 compiles the compiler (`make stage0`) | 37 s with 8 jobs, 71 s serial; 0.9 GB | as long as its chain of module interfaces: more jobs gain nothing |
| stage 1, C path: stage 0 compiles `pa68c` and `pa68ir` to C, gcc builds them | about 80 s, the two at once | gcc dominates |
| stage 1, native path: the same through E3 | 14 s | 6.9 GiB a compile under stage 0 (18 before X99) |
| a fixpoint (either path): the 15 drivers by stage 0 and by stage 1, the C texts, the native texts and the IR dumps compared | 116 s with five sources at once (`FIXPOINT_JOBS`), 9.6 min one after the other | per source: stage 0 takes 3 s for the C text, 8 s (27 GiB) for the native text, 4 s (9 GiB) for the IR dump; stage 1 6 to 10 s each |
| `make check` | 10 min 32 s to 12 min 39 s with the two halves side by side and the build (2026-11-22, other runs beside it); 8 min 50 s one target after the other, 5 min 15 s side by side (2026-11-17) | 13 min 20 s before that, with the session transcripts one after the other; 22 min 40 s that morning, when the text of a small program still had a body for every routine of the prelude (X78). On 2026-11-19, with the checks added since and other work beside, 8 min 40 s to 10 min side by side. A check is some twenty thousand compilations side by side and has more system than user time: a compilation takes 0.25 s of system time alone and 0.75 to 1.2 s beside 31 others, which contend in the system, among other things for the file of the prelude that each reads a byte a system call (found with X96; in the ROADMAP) |
| a slice's whole validation (check, both fixpoints side by side, the stage-1 determinism suite, 160 generated programs, 60 generated foreign calls, 240 generated module programs), in three lanes | 11 min 44 s to 13 min 37 s (2026-11-22); 7 min 20 s (2026-11-17) | 14 min 30 s before that, in two lanes; 27 min that morning; 98 min until 2026-11-11 |

Until X38 a fixpoint took 32 minutes, 25 of them in the IR dumps: the dumper handed the symbol row, which it held as
a name, to a routine with a value parameter, once an instruction, and a row is copied when it is dereferenced: 47 s
and 167 GiB under stage 0 (67 s and 191 GiB under the C-built stage 1) to write 23 MB.

The first customer, the natively built stage-1 compiler on the compiler's own sources (about 30k lines, the native path,
`--opt`): 10.3 to 11.1 s at one worker, 6.3 to 7.3 s at 16, no gain beyond; 2.7 to 3.5 GB peak. The C path of the same
compile: 6.1 to 6.9 s at one worker, 4.3 to 5.1 s at 16. The emitted texts are identical across worker counts. The
parallel parts are the compiler's own `DPAR FOR` maps (the optimiser and both emitters); the front end is serial.
History: 18.0 s before X5b, 11.1 s after it, 10.4 s after ST1.

## The whole matrix (`make nightly`)

`tests/tools/matrix.py` runs the matrix in one go and leaves a report: the suites of `make check` (read from the
Makefile so that the list stays in step), the long differentials over the corpora, the worker matrix, the MPFR
comparison, both fixpoints (building the stage-1 compilers), the determinism suite on the stage-1 interpreter, the
timing judge of separate compilation (`check-septime`, about an hour), the builds for the lower levels (X170b:
`BUILD/x86-64-v3` and `BUILD/x86-64` made with `PA68_MARCH`, each its `check-level` and its whole check with the halves
side by side; each build about a minute and a half, its check-level half a minute, its whole check about fourteen
minutes (the baseline build's: 826 s), so about half an hour for both), and the generated programs of the three profiles
with a seed taken from the date, across every engine, the optimiser, the worker counts and the oracles. Each step's
output goes to `build/nightly/<date>/<step>.log`; the report `build/nightly/<date>.md` (also `latest.md`) holds one
table of steps with status, summary and time, the versions involved and the tail of every failing log; the disagreeing
generated programs lie under `build/nightly/<date>/fuzz-<profile>/`. `--only` and `--skip` select steps, `--count` the
programs per profile, `--seed` overrides the date's seed. A step runs in a session of its own, and at its time limit
(`--timeout`, two hours) the whole group is ended: make and everything below it (`matrix.py --self-test`, in `make
check-limits`, shows it). `tools/nightly.sh` is the wrapper for cron (it keeps the last thirty reports); scheduling it
is the operator's choice, the repository installs nothing.
