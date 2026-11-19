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
| `check-diff-engines`, `check-diff-native`, `check-opt-corpus` | E1, E2 and E3 against each other over the corpora and the own programs; E2 against E3 with the overflow check; the three with `--opt` |
| `check-workers` | the parallel programs on both compiled engines under 1, 4 and 128 workers, and under the collector's stress mode |
| `check-par`, `fuzz-par` | generated programs of nested parallel clauses: the reference interpreter against the compiled engines, whose runtime has the same discipline written a second time (below) |
| `check-modgen`, `fuzz-mod` | generated programs with modules declared in ranges and in packets: every engine, the reference interpreter too, against a model of the facility that says what each program prints (below) |
| `fuzz-trims` | generated trims and revised lower bounds of rows of one to three dimensions, with and without elements, at the ends of the integers: every engine against a model in exact integers (`tests/tools/trims-gen.py`; the table of `check-limits` is drawn by quota from the same generator) |
| `check-mcts` | the MC ALGOL 68 Test Set, where the workspace has the file: every program on three engines against a table of outcomes and output hashes (below) |
| `check-fp`, `check-fp-stage1` | the determinism suite: bitwise results of arithmetic, functions, conversions and reductions across the engines (§10.9), also on the stage-1 interpreter |
| `check-math` | the elementary functions against MPFR, in every format, fast and slow path, directly and through the prelude (`doc/floating.md`) |
| `check-fuzz`, `fuzz` | generated programs across the engines and the oracles (below) |
| `check-fixpoint`, `check-fixpoint-c` | the compiler compiled by itself, natively and through C: what a stage-1 compiler makes of every source of the toolchain is byte-identical to what stage 0 makes of it, as C text, as native text and as IR dump (the native text since X23: until then no check ran the native emitter of a self-compiled compiler, and one built through C could not emit native code) |
| `check-self` | the compiler's sources through its own front end; no module, driver or library applies an identifier before its declaration is elaborated (`tests/tools/forward-use.py`: a routine called early is tolerated by GNU Algol 68 and the native backend and fails on the C backend and the reference engine); the interpreted parser against the compiled one |
| `check-options` | the overview of the switches (`doc/options.md`) against the drivers' own option tables, the names of the checks, the tuning items, the processors and the targets, both ways; the document's command lines run as they stand; what every tool and wrapper answers to `--help` and to a switch it does not take (status 2, one line), a value switch without its value, a lone `--`, and that an engine hands what stands behind its program on to the program; the wrappers' own switches (`-o` and `-L` without a value, `-o` given to a wrapper that runs the program, a wrapper given nothing, a program made and run with its file behind a lone `--`) |
| `check-start` | what the start of a program costs (X96, `doc/native.md`): the constants of the elementary functions are the numbers meant, and limb for limb those of before; the compiler's rule for what a runtime core holds and elaborates, on small cores compiled, linked and called, and on the core itself; the runtime's reader of the platform record against a model on generated systems, read once a process, and the record of the prelude on every engine; the page faults and the time of a start, natively and through C, against a C program that does nothing (a start takes 792 to 812 page faults above that program's and 3.8 to 4.0 times its time; bounded at 850 and 7) |
| `check-gc`, `check-dwarf`, `check-repl`, `check-jit`, `check-lib`, `check-purity`, `check-dispatch`, `check-style`, `check-prelude`, `check-limits`, `check-ffi` | the collector under stress, the debugging information, the REPL transcripts on both engines, the JIT, the libraries, the purity classification, the dispatch tables, the house style, the generated prelude current, the limits that end a program which runs away with memory, the foreign interface: the reference interpreter's caller of C functions tried from C (arguments on the stack, every kind of result, 128-bit integers, long double, the loading of libraries); the programs of `tests/ffi` with a library of C functions of their own (`tests/ffi/ffitest.c`, named in a link pragmat and found through `-L`) on the four engines and the interpreting session, the compiled ones with the optimiser too; a C function and a library that do not exist, on every engine (the calls of the C library's own functions are run tests: `tests/run/foreign.a68`; the long double values beyond binary64 run on the stage-1 interpreter in `check-fp-stage1`); and 24 seeds of generated calls of C functions (`tests/tools/ffi-gen.py`, below) |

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
  compiler on an internal error (`limited.tool_crashed`). Every harness runs the tool once more and prints a line
  `FLAKE`; a validation's scan counts such lines, so one is looked at and not lost.
- Every program run has a time limit, and the limit ends the whole process group (`tests/tools/limited.py` for the
  tools that run one program at a time): a program that does not end is a failure of that program.
- The whole check is two halves that may run side by side (`make check-one` and `make check-two` at once;
  `make check` is the two, one after the other; `make print-checks` lists the targets). What makes that right is
  said where the Makefile names them: every target writes only files of its own in the build directory, every
  program has a directory of its own, and what both halves need (stage 0 and the runtime: `make all`) is made
  before either starts. A new target goes into one of the two lists, and one that writes where another target or
  `make fuzz` writes goes into the same half as that one.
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
  so). What the system time of compilations side by side is made of now is the storage of the compiler:
  253 000 page faults a compilation, and 0.70 s of system time each at 32 at a time where one alone takes 0.19
  (in the roadmap).
- The checks run under that limit, and a user's shell gives 8 MiB: what holds under the first says nothing about
  the second. The compiled session, the second line the README shows a reader, ended with `the stack is
  exhausted` before its first input from the day its prelude needed more than 8 MiB (64 MiB when the owner
  reported it on 2026-11-18), and the compiler alone faulted on native text; no check saw either. `make
  check-limits` therefore runs the tools as a user starts them, under a soft limit of 8 MiB
  (`tests/tools/byhand-check.py`): the rule on a program linked with the object
  (`tests/native/ownstack_test.c`: the limit named, a hard limit below it, a limit set in place, a gigabyte of
  stack from the limit of a shell with the address space not randomised, where a limit raised in place ends at
  128 MiB for certain, the arguments kept), the object among the symbols of every program of the
  stage, the compiler alone, and the lines of the README's first program as they stand there, in their order.
  A new program of the bootstrap stage goes into `PROGRAMS` and has the object from there; a line a reader is
  told to type goes into that block of the README, or into the check. Under a stack limit the C library gives a thread that names no stack size the whole limit as its
  stack: the pools of the check tools give their threads 4 MiB, the runtime's workers have always named their size.
- An allocation without an end is ended by a watcher in the check tools, which goes by the memory in use
  (`tests/tools/limited.py`). The system's own data limit cannot be a default: it counts address space, and a program
  of the parallel runtime reserves 1.25 GiB of it for every worker (160 GiB at 128 workers; `PA68_DATA_KB` sets one
  for a run that wants it). A tool that imports `limited` has a thread that looks five times a second at every
  program the tool has started (a child of the tool with everything below it, and what such a program left behind
  in its session), adds up the resident memory of its processes and ends the program, with everything below it,
  - when it holds more than the limit for one program: `PA68_CHECK_MEM_GIB`, 64 unless set (the largest program of
    the checks is the stage-0 compiler on the compiler, about 18 GiB since X79 (it was 34); a session of the
    interactive engine reaches 23), 0 for no limit;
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
  (the compiled ones and the interactive engine) with the failure `resource exhaustion`, status 71, after what the
  program had printed and with the text that lies beside the program (`FILE.diag`). The same holds for a recursion
  inside a parallel constituent, whose failure names the constituent's stack, and inside the units of a `DPAR` with
  four workers (a constituent's stack and a worker's have a guard below them; the handler of the fault runs on a
  stack of its own), and for memory the system refuses to the system layer itself (`tests/native/exhaust_test.c`:
  the copy of a file name of 2 GiB under a data limit of 512 MiB; the collector's tables meet a refusal only by
  chance). It tries the watcher on programs that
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
  transcript of twenty inputs takes ten seconds and, at the first stage, up to 18 GiB; one after the other the 44
  transcripts were a quarter of the whole check). A fixpoint compiles `FIXPOINT_JOBS` sources at once (5; each is six
  compiles, the largest about 18 GiB), and each of its six compiles must succeed: two dumps that fail alike are not
  equal dumps.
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
strings, `T`/`F`); the alternatives of a case clause are enclosed clauses, as the Report asks (RR 9.4.1.c).

Profiles: `report` (Genie and the PA/68 engines), `ga68` (output through `puts`, no reals: GNU Algol 68 has no Report
transput and its `REAL` is binary32), `pa68` (adds `LONG INT`, `BITS` and the elementary functions: the PA/68 engines
among themselves). `a68gen.py --seed N [--profile P] [--size N]` prints one program.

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
the accessors of the module around it; and it accesses them wherever it likes, also textually before the declaration and in the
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
wrong module shows in a value. Heads call siblings, the module around and publicized modules, with and without
`PUB`; access clauses call what is seen where they stand, in one revelation or a chain of two, around a closed
clause, a loop or a choice, also textually before the declaration. A program has one or two packets of its own,
found by their names; every second program is given them. Where a program has a publicized module of an
indication of its own that is called through a revelation, the program is written once more without that `PUB`,
and the reference interpreter must refuse that text (`E-MOD-2` for a module of that declaration). This generator
and its model were written by the independent review of M2d-2 for that slice's defects; with the loops standing
bare it also meets the old defect that X72 corrected, in three programs of 240.

`make check-modgen` runs 60 programs of each kind, a validation 120 of each. What the tool reaches by itself was
measured with the 60 programs of the check against the defects planted for the module slices whose places are
still in the sources: of the 35 planted for publicized modules (M2d-2) both kinds together reach 27 (the first
kind alone 14), of the 39 planted for M2d-1 and its review 24 (the first kind alone 19). What is
left needs what neither kind makes: module declarations in enquiry clauses, operators that a module publicizes,
cycles, clashes and the other texts that must be refused, sessions, deterministic bodies, semaphores.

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
| stage 1, native path: the same through E3 | 14 s | 18 GiB a compile under stage 0 |
| a fixpoint (either path): the 15 drivers by stage 0 and by stage 1, the C texts, the native texts and the IR dumps compared | 116 s with five sources at once (`FIXPOINT_JOBS`), 9.6 min one after the other | per source: stage 0 takes 3 s for the C text, 8 s (27 GiB) for the native text, 4 s (9 GiB) for the IR dump; stage 1 6 to 10 s each |
| `make check` | 8 min 50 s one target after the other, 5 min 15 s with the two halves side by side (2026-11-17) | 13 min 20 s before that, with the session transcripts one after the other; 22 min 40 s that morning, when the text of a small program still had a body for every routine of the prelude (X78). On 2026-11-19, with the checks added since and other work beside, 8 min 40 s to 10 min side by side. A check is some twenty thousand compilations side by side and has more system than user time: a compilation takes 0.25 s of system time alone and 0.75 to 1.2 s beside 31 others, which contend in the system, among other things for the file of the prelude that each reads a byte a system call (found with X96; in the ROADMAP) |
| a slice's whole validation (check, both fixpoints side by side, the stage-1 determinism suite, 160 generated programs, 60 generated foreign calls, 240 generated module programs), in three lanes | 7 min 20 s (2026-11-17) | 14 min 30 s before that, in two lanes; 27 min that morning; 98 min until 2026-11-11 |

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
comparison, both fixpoints (building the stage-1 compilers), the determinism suite on the stage-1 interpreter, and the
generated programs of the three profiles with a seed taken from the date, across every engine, the optimiser, the worker
counts and the oracles. Each step's output goes to `build/nightly/<date>/<step>.log`; the report `build/nightly/<date>.md`
(also `latest.md`) holds one table of steps with status, summary and time, the versions involved and the tail of every
failing log; the disagreeing generated programs lie under `build/nightly/<date>/fuzz-<profile>/`. `--only` and `--skip`
select steps, `--count` the programs per profile, `--seed` overrides the date's seed. `tools/nightly.sh` is the wrapper
for cron (it keeps the last thirty reports); scheduling it is the operator's choice, the repository installs nothing.
