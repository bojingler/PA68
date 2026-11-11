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
| `check-gc`, `check-dwarf`, `check-repl`, `check-jit`, `check-lib`, `check-purity`, `check-dispatch`, `check-style`, `check-prelude` | the collector under stress, the debugging information, the REPL transcripts on both engines, the JIT, the libraries, the purity classification, the dispatch tables, the house style, the generated prelude current |

The litmus programs of §4.4.6 (L1–L4) are own tests (`tests/run/par_l*.a68`) with the specification's outcomes as
goldens, run by every engine target and by `check-workers`.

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

## Bootstrap timings (2026-11-10, a 128-core box, other validations running alongside)

| Step | Wall clock | Notes |
|---|---|---|
| stage 0: ga68 compiles the compiler (`make stage0`) | 37 s with 8 jobs, 71 s serial; 0.9 GB | |
| stage 1, C path: stage 0 compiles `pa68c` and `pa68ir` to C, gcc builds them | about 2 min | gcc dominates |
| stage 1, native path: the same through E3 | 23 to 24 s | |
| fixpoint, C path: the 15 drivers by stage 0 and by stage 1, texts compared | 22 to 25 min, about 5 min more with the native texts (X23) | stage 0's speed sets it: its IR dump of the compiler takes 43 s and 165 GB (ga68's runtime never frees), its C text 3 s, its native text 8 s |
| fixpoint, native path | 22 to 24 min | |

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
