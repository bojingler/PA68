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
| `check-fp`, `check-fp-stage1` | the determinism suite: bitwise results of arithmetic, functions, conversions and reductions across the engines (§10.9), also on the stage-1 interpreter |
| `check-math` | the elementary functions against MPFR, in every format, fast and slow path, directly and through the prelude (`doc/floating.md`) |
| `check-fuzz`, `fuzz` | generated programs across the engines and the oracles (below) |
| `check-fixpoint`, `check-fixpoint-c` | the compiler compiled by itself, natively and through C: what a stage-1 compiler makes of every source of the toolchain is byte-identical to what stage 0 makes of it, as C text, as native text and as IR dump (the native text since X23: until then no check ran the native emitter of a self-compiled compiler, and one built through C could not emit native code) |
| `check-self` | the compiler's sources through its own front end; no module, driver or library applies an identifier before its declaration is elaborated (`tests/tools/forward-use.py`: a routine called early is tolerated by GNU Algol 68 and the native backend and fails on the C backend and the reference engine); the interpreted parser against the compiled one |
| `check-gc`, `check-dwarf`, `check-repl`, `check-jit`, `check-lib`, `check-purity`, `check-dispatch`, `check-style`, `check-prelude`, `check-limits`, `check-ffi` | the collector under stress, the debugging information, the REPL transcripts on both engines, the JIT, the libraries, the purity classification, the dispatch tables, the house style, the generated prelude current, the limits that end a program which runs away with memory, the foreign interface: the reference interpreter's caller of C functions tried from C (arguments on the stack, every kind of result, 128-bit integers, long double, the loading of libraries); the programs of `tests/ffi` with a library of C functions of their own (`tests/ffi/ffitest.c`, named in a link pragmat and found through `-L`) on the four engines and the interpreting session, the compiled ones with the optimiser too; a C function and a library that do not exist, on every engine (the calls of the C library's own functions are run tests: `tests/run/foreign.a68`; the long double values beyond binary64 run on the stage-1 interpreter in `check-fp-stage1`); and 24 seeds of generated calls of C functions (`tests/tools/ffi-gen.py`, below) |

The litmus programs of §4.4.6 (L1–L4) are own tests (`tests/run/par_l*.a68`) with the specification's outcomes as
goldens, run by every engine target and by `check-workers`.

How the checks themselves behave (the rules a new check keeps, 2026-11-11):

- A check writes nothing into the source tree, not even a file's own text back: a new time stamp on a module makes the
  next `make` rebuild the compiler under whatever runs beside it. What a check generates lies in a temporary directory
  or under the build directory.
- Every program run has a `TMPDIR` of its own (`run-check.py`, `diff-check.py`), removed afterwards; a test that needs a
  scratch file takes its place from there (`getenv ("TMPDIR")`), never a fixed name in `/tmp`, so that two checks at
  once do not meet. The wrappers `pa68crun` and `pa68nrun` put their executables there too.
- Every program run has a time limit, and the limit ends the whole process group (`tests/tools/limited.py` for the
  tools that run one program at a time): a program that does not end is a failure of that program.
- Every program a recipe starts runs under a stack limit, which it hands on to whatever it starts (`tools/limits.sh`,
  the shell of the Makefile's recipes: `PA68_STACK_KB`, 8 GiB unless set): a tool or a program that recurses without
  an end fails by itself and does not take the machine's memory. The tools used to lift the stack limit altogether
  (the stage-0 compiler's stack grows with its input; the compiler on itself needs 0.36 GiB): a recursion without an
  end in the compiler then took 120 GiB in half a minute and the machine's 876 GiB in three, and the kernel ended a
  process of its own choosing. The wrappers `pa68cc`, `pa68nc` and `pa68jrun` ask for the same stack when they are
  used by hand. Under a stack limit the C library gives a thread that names no stack size the whole limit as its
  stack: the pools of the check tools give their threads 4 MiB, the runtime's workers have always named their size.
- An allocation without an end is ended by a watcher in the check tools, which goes by the memory in use
  (`tests/tools/limited.py`). The system's own data limit cannot be a default: it counts address space, and a program
  of the parallel runtime reserves 1.25 GiB of it for every worker (160 GiB at 128 workers; `PA68_DATA_KB` sets one
  for a run that wants it). A tool that imports `limited` has a thread that looks five times a second at every
  program the tool has started (a child of the tool with everything below it, and what such a program left behind
  in its session), adds up the resident memory of its processes and ends the program, with everything below it,
  - when it holds more than the limit for one program: `PA68_CHECK_MEM_GIB`, 64 unless set (the largest program of
    the checks is the stage-0 compiler on the compiler, about 30 GiB; a session of the interactive engine reaches
    23), 0 for no limit;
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
  failures reported in the order of the file names. A fixpoint compiles `FIXPOINT_JOBS` sources at once (5; each is six
  compiles, the largest about 30 GiB), and each of its six compiles must succeed: two dumps that fail alike are not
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
mode). Generated: every scalar mode as a parameter and as the result, up to fourteen parameters, so that every class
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
sixteen-byte argument misplaced on the stack after an odd number of stack words (`ROADMAP.md`, X52). With that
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

## Bootstrap timings (2026-11-11, a 128-core box, other work running alongside)

| Step | Wall clock | Notes |
|---|---|---|
| stage 0: ga68 compiles the compiler (`make stage0`) | 37 s with 8 jobs, 71 s serial; 0.9 GB | as long as its chain of module interfaces: more jobs gain nothing |
| stage 1, C path: stage 0 compiles `pa68c` and `pa68ir` to C, gcc builds them | about 80 s, the two at once | gcc dominates |
| stage 1, native path: the same through E3 | 14 s | 30 GiB a compile under stage 0 |
| a fixpoint (either path): the 15 drivers by stage 0 and by stage 1, the C texts, the native texts and the IR dumps compared | 116 s with five sources at once (`FIXPOINT_JOBS`), 9.6 min one after the other | per source: stage 0 takes 3 s for the C text, 8 s (27 GiB) for the native text, 4 s (9 GiB) for the IR dump; stage 1 6 to 10 s each |
| `make check` | 5 min 20 s | 23 min until V1: the corpus sweeps ran one file at a time, and two programs that never end were waited for |
| a slice's whole validation (check, both fixpoints side by side, the stage-1 determinism suite, 160 generated programs), in two lanes | 9 min | 98 min until 2026-11-11 |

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
