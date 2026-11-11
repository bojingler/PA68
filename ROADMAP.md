# PA/68 roadmap

What is done, what is being validated, what comes next. Updated with every slice that lands
(last update 2026-11-11). The normative basis is the Foundation Specification in `spec/`; the
implementation documents are in `doc/`; the Makefile targets named below are the checks that
gate every commit (`doc/validation.md`).

## Where the project stands

PA/68 is self-hosting: stage 0 is compiled by GNU Algol 68, stage 1 by stage 0, and stage 1
reproduces itself through both compiled paths (`make stage1 check-fixpoint`,
`make stage1-c check-fixpoint-c`). Four engines run one typed IR and agree on every test program
and corpus, and with Algol 68 Genie and GNU Algol 68 on generated programs. The default toolchain
needs no library beyond libc. Bootstrap timings (`doc/validation.md`): stage 0 in 37 s, stage 1 natively in 14 s,
each fixpoint in about 2 min, `make check` in 5 to 6 min; the compiler compiles itself in 10 s at one worker and
6.5 s at 16.

| Milestone | Content | Reached |
|---|---|---|
| A | reference interpreter E1: both corpora, the parallel clauses with explored outcome sets | 2026-11 |
| First Outcome | the self-hosting fixpoint, corpora on E1 and E2, the Foundation documents in `spec/` | 2026-11 |
| B | the Report's transput: formats, files, channels, events, straightening, binary transput (`doc/transput.md`) | 2026-11-06 |
| C | the native x86-64 backend E3 with DWARF line tables and the precise collector (`doc/native.md`) | 2026-11-07 |
| D | the full diagnostics, floating-point conformance, the purity classification (`doc/purity.md`), the first libraries (`doc/libraries.md`) | 2026-11-07 |
| R | the parallel runtime: worker pool, tasks and futures with the specification's failure outcomes, the Report's parallel clauses as fibers (`doc/cabi.md`) | 2026-11-08 |
| X | the IR optimiser, register homes, the processor facts and `pa68tune`, the interactive engine E4 with the JIT (`doc/repl.md`) | 2026-11-08 to 09 |
| L | decoupling: the native ladder as the default, the Boehm collector closed, the elementary functions of every format as PA/68 text, correctly rounded (`doc/floating.md`) | 2026-11-09 |
| V | the validation matrix: engines × workers × seeds × optimiser, the fuzzing harness over the four oracles, `make nightly` with a report | 2026-11-09 |

## Releases and version numbers

The project is pre-alpha. From here to a first release it passes three stages, each with the conditions
that close it (decided 2026-11-11):

| Stage | Means | Reached when |
|---|---|---|
| Alpha, `0.1.0` | the first numbered state: what the tools accept is sound as far as we know, and a build can be named | the soundness corrections under way have landed (the purity and capture rules on modules and on the bounds of modes, futures that outlive their environ); `make nightly` is the standing gate; the tools install into a prefix (`make install`) and answer `--version` |
| Beta 1, `1.0.0-beta.1` | the language is closed and sound: a program that is accepted keeps its meaning from here on | every construct of the Foundation Specification is implemented or excluded by name in a conformance statement; the foreign interface (`NEST C`) and modules with visibility through `ACCESS` alone and interface files are there; no soundness defect of the deterministic extensions is known, and an independent review of the front end's rules has confirmed it; the diagnostic codes are frozen; the nightly matrix has been clean for fourteen nights in a row with no disagreement between the engines |
| Beta 2, `1.0.0-beta.2` | the toolchain stands on its own: someone outside the project installs it, writes programs and reports against a version | the first complete cut of the standard library, with a mathematical library of our own and the double-double operators; the bootstrap needs a C compiler only (a snapshot of stage 1 as C text), no longer GNU Algol 68; one driver with stable options and the users' documentation; the repository is public, with a changelog and the issues open; a published performance baseline gates regressions |
| `1.0.0` | the promise of stability | release candidates without a finding; a second target passes the matrix |

Version numbers follow semantic versioning. Below `1.0.0` the second number rises with everything that
changes what a program means or what the tools accept, the third with corrections. The number is written
once, in `src/sysio/sysio.a68` (`pa68_version`; `make version` prints it), and every tool and wrapper
answers `--version` with its name, that number and the release of the Foundation Specification it
implements, which is a number of its own (`make check-version`). A number that ends in `-dev` is the state
of development towards that release (now `0.1.0-dev`): such a build is identified by its commit. A release
is made only from a commit that has passed the whole matrix. No release is packaged, and none is tagged,
before the repository is public: until then the number and the commit are all there is.

## The style review (complete 2026-11-10)

A review of the sources against the house style (`doc/bootstrap.md`, the `algol68-style` skill)
found eight bugs and eight recurring patterns; the fixes land slice by slice, each verified by an
A/B of two stage-0 builds (emitted text byte-identical), the full check and both fixpoints.

| Slice | Content | State |
|---|---|---|
| X11 | emitted text as displays of pieces, never concatenations | landed b4c0007 |
| ST0 | the review's bugs: a lexer read past the end, formatless `read` of a `REAL`, the picture editor's rounding, a missing conformity constituent, five fixed-size stacks, the verifier's labels; `dump_instr` as a dispatch row | landed 6c97fe6 |
| ST1 | the hot paths: `whole` in one allocation, name sets as rows, growth by doubling, symbols as indices | landed 10c76fc |
| ST2 | the five tree walks dispatch on the node kind through rows; the operand-shape table in `IR` with the verifier on it | landed 1ccc723 |
| ST3a | the engines' holes dispatch on group and variant, never on the name's text; dead routines out | landed 8013e1d |
| ST3b | operand forms, address and `.loc` lines as pieces; the emitters' mode-kind cascades as tables | landed a5473a0 |
| ST4a | the `DRIVER` module: what the twelve command-line tools shared by copy, options as tables | landed d9d59bd |
| ST4b | the prelude's real formats as values, one routine for edited pictures, 105 `COMMENT` headers | landed 2dbf18a |
| ST4c | names that take one value take it in one chained assignation; `make check-prelude` in the full check | landed 7e7608f |
| ST5a | the file record's positions under the Report's names: `cpos` and `lpos` (RR 10.3.1.3, 10.3.1.1), compared with `BEYOND`; a book in memory keeps its pages (writing after `newpage` overwrote the first page) | landed a3b36cf |
| ST5d | the picture editor yields the edited string or nothing, a union in place of a flag and an out-parameter; its six callers are one routine | landed 0ae86c9 |
| ST5c | the coercer's a priori mode as a union: a mode, the balance of a clause that awaits one, or the tentative mode of a hip; the reserved negative codes are gone, and a routine that works on a mode cannot be handed the other cases | landed e1fa718 |

## Completing the Report's standard environment

| Slice | Content | State |
|---|---|---|
| `BYTES` | `L BYTES` as the structure of RR 10.2.2.h in five lengths (8 to 128 characters): widening to the row, the operations of RR 10.2.3.9 as prelude text, transput by straightening; no engine has code of its own for it | landed 44548eb |

## Conformance and diagnostics

| Slice | Content | State |
|---|---|---|
| C2 | a variable captured by a deterministic body is a value inside it (5.3.1 rule C2, 5.3.2b): the coercion pass gives the identifier the value's mode, so a slice, a trim, a selection or a balance of it works, through nested bodies too. Until now `a[i]` and `x OF p` inside `DPAR`, `DPAR FOR` and `ASYNC` failed at run time on every engine (the specification's own example `ASYNC (sum (buf [1 : k]) / k)` among them) and `(r OF p)[i]` was rejected. A `DPAR FOR` may be the yield of a serial clause (the body of another). The program generator writes deterministic bodies | landed fae1c98 |
| CW | the warning `W-conformity` (decided 2026-11-10): a conformity clause without an `OUT` part that names no alternative for a constituent of its union yields `SKIP` for such a value, silently until now; the warning says whether that is an undefined value or, in a void position, nothing done, and follows an `OUSE` chain over the same value. A warning never stops a tool | landed 87946cc |
| X12 | the logical path of a task in the runtime. A defect: after a body awaited a pending future, which one worker runs in place, a later failure of the body was reported under the future's path (the path is saved and restored as text now). The cost: a `DPAR FOR` chunk formatted the index of every iteration into the path; it is completed when it is read, and an iteration of `map_real` costs half (35 to 17 ns an element, a loop 5 ns) | landed 9d10ca7 |
| X13 | the long copy, and what the runtime says about where threads run. A copy of 8 MiB or more is done by several workers, their number measured in while the copy runs; each is bound to a chiplet of its own for as long as it runs (a chiplet's path to memory is what a copy exhausts): a gibibyte in 13 ms, against 27 ms with the same threads placed by the scheduler and 38 ms for the C library on one core. The workers themselves stay unbound (bound for good they meet every other program's workers: measured, and withdrawn); idle ones are woken singly. An assignation of rows without gaps moves the elements at once | landed 0228192 |
| X14 | storage for long rows: a block of 4 MiB or more is mapped from the system instead of being zeroed by one thread before the program writes it, with huge pages where the system offers them. The library's map over 8 million elements at 16 workers: 0.17 s (0.30 s before; the plain loop 0.20 s); 28 copies of a row of 512 MiB: 1.4 s (3.0 s) | landed 333f70a |
| X15 | the assignation of a row taken from a name copies once: the engines took a copy of the row and then assigned it; where the elements are copied as bytes the assignation takes them from the name's own storage. 28 assignations and copies of a row of 512 MiB at 16 workers: 0.59 s (3.06 s before X13, 1.09 s after X14) | landed 8193859 |
| X16 | the task queue. One lock and one queue held the pool: a reduction of 8 million elements took the lock 4.5 times a task, and from 16 workers on most of the threads' time was waiting for it. Now every worker has a queue; the creating worker runs its children at the join in index order, idle workers take the oldest task of any queue, and a worker blocked at a join or an await runs only what its wait needs; sleepers are woken one by one. The reduction at 16 workers: 0.37 to 0.22 s, at 128: 0.88 to 0.15 s; pairs of tasks of a microsecond cost about what one worker takes (two to three times that before). Three defects of the pool that two reviews found on the way are closed with it: a task that failed or was cancelled between spawning the units of a `DPAR` and joining them left them writing into its frame (a crash in two runs of five of the program that shows it); a task waiting at a join could start a future nobody awaits and never return (8.9); and cancellation did not reach what lay below a cancelled child, so a program with one failing child could run for minutes or for ever where one worker ends at once (5.11.2). A randomised test of the pool (`tests/native/pool_test.c`) is part of the worker tests. Four review rounds went over it; the last one's findings are in a pass of its own, after X20 in the history: idle workers take the oldest task a worker has queued, child or future (with the children first, a future created before a tree of pairs was started only at its await: 4.6 s where 2.6 s do at four workers), and only a worker that is running a task owes a cancellation point after an outcome is fixed (the main thread waiting in a read, a worker looking for work or a thread the system refused kept the poll flag raised for everybody). A fifth review found no wrong result, hang or crash in that pass and four things to close, done in a pass after X21: the user task of a session that failed between its spawns could go back to its host owing a cancellation point (487 of 200 000 such failures, none now); a cancelled task looking for work at an await went on looking for the whole search time; the report counted futures an idle worker took, stale entries included, where it now counts those it started; and the stamp of a queue's oldest task is stored without ordering (it is a hint). The review's main finding is a price of the order itself and stays: futures nobody awaits take idle workers from children somebody waits for (`doc/cabi.md`, the queues) | landed 09d6fac, 3bde4ab, 8237d5f |
| X17 | the size of a `DPAR FOR` chunk. Four chunks a worker, whatever an iteration costs, made a task of every iteration of a short loop on many workers. The creating worker now runs the first iterations itself, measures them, and cuts the rest into chunks of 20 microseconds or more; a loop too short to gain is run to its end where it was created. 20 000 loops of 256 short iterations: 0.28 s at every worker count (0.27 s on one worker; 2 s at 16 and 18 s at 128 before); loops of iterations of a microsecond at 128 workers: 1.6 to 0.14 s | landed 0268dd4 |
| X18 | the body of a `DPAR FOR` is a chunk routine: the loop over a chunk's iterations is in the IR, around the body, and the runtime calls it once a chunk; before, the runtime called a thunk for every iteration, which copied the captured values and called the body. The map over 8 million elements with the body in place, one worker: 0.60 to 0.38 s (the loop into an existing row 0.22 s); the library's `map_real`: 0.69 to 0.49 s, which is what the loop through a routine parameter takes | landed a49433b |
| X19 | the leaves of the reduction tree: the trees of one to four elements are written out in `rt/lib/parallel.a68` and the sums have trees of their own with the operator in place, the same trees without a call of a routine for every element; bitwise the same results. `sum_real` of 8 million elements: 1.42 to 0.39 s with one worker (the plain loop 0.19 s), 0.19 to 0.12 s with 16. A defect closed with it: the midpoint of a range was `(lo + hi) OVER 2`, which rounds towards zero, so a reduction, scan or sort of a row with negative bounds never ended; every tree depends on the number of elements alone now | landed bf892ff |
| X20 | the real check in place: the native backend called the runtime after every binary64 operation to see whether the result was infinite or NaN; it tests the exponent in place now and calls only to fail. Three operations an iteration, 40 million iterations: 0.51 to 0.30 s, which is what `--check=no-real` takes | landed 57c1db0 |
| X21 | a routine in which no collection can come has a bare frame. A small routine paid more for its frame than for its work: zeroed whole, linked into the collector's chain at entry and unlinked at exit. The native emitter now decides per routine whether a collection can come while it is the top frame: no instruction that allocates or polls, no call of compiled code, no task, no loop, no jump landing in it, and of the operations of the runtime only those of the plain modes, which never collect. Such a routine is a leaf; its frame is not linked, its map not consulted, and only its header and declaration slots are zeroed. The loop that calls a routine parameter for every element: 0.41 to 0.38 s. `tests/gc/bare.a68` under the collector's stress mode, and `tests/tools/frames-check.py`, which asserts on the native text which routines are bare and which are not (a compiler with the defect put in passed the values and failed the assertion) | landed af6bf23 |
| SL1 | the Standard Library Corpus begins: `KERNELS` and `TEXTS` in `rt/lib`. A kernel searches or counts over a range of indices and knows nothing of the row: its caller gives it a routine that answers for one piece with a plain loop, and the kernel decides by the size of the range whether that is one call in place or leaves for tasks (a search takes blocks of doubling length, so it never looks far beyond its answer). The leaf is half the first-level cache, from the platform record; no result depends on it. `TEXTS` is what `memchr`, `memrchr`, `strstr`, `strpbrk`, `strspn` and `memcmp` offer, on code points: `find_char`, `find_last_char`, `count_char`, `find_in_set`, `find_not_in_set`, `find_text`, `find_last_text`, `count_text`, `first_difference`, `compare`. Ten searches of a text of 64 million characters held as a value: 1.40 s with one worker (the plain loop 1.12 s), 0.12 s with 16, 0.07 s with 64; with the text in a variable every call copies it first (0.54 s with 16) | landed 3dd4c36 |
| X26 | the purity and capture rules hold for every unit but the standard environment. The checks took every unit before the program for the standard environment, whose facilities are bound statically: so a pure routine could write a public variable of a module, the body of a `DPAR FOR` could assign to one (shared state in a deterministic body), and a module's own routine could say `PURE` and write the module's variables, all without a diagnostic. Now only the units that define `STANDARD`, `GA68` and `JIT` are the standard environment; a module is checked like the program (`E-PURE-1`, `E-EFF-1`, `E-EFF-4`, `E-CAP-4`). The compiler's own modules had never been checked either: 32 places, now put right (the token and instruction names are values built by routines; five rows of the native emitter's prepass are held as values by the pure bodies that read them; two routines stand before the pure texts that apply them) | landed 53d072f |
| X27 | the bounds of a mode declared outside a body and elaborated inside it belong to the body. An actual declarer elaborates the bounds of the modes it names where it stands: `V tmp` inside a pure routine elaborated the bounds of `MODE V = [1 : bump] INT` declared outside it, and nothing looked at them, so a pure routine or a deterministic body could run any routine and read any variable there. The effects pass now takes such bound units as text of the body (through structures and further modes): their calls and operators come under its rules, a value they apply is a capture of the body, which the lowering finds under the body, and a variable is refused (`E-PURE-1`, `E-EFF-1`). Our own sources needed no change | landed 59c6aae |
| X28 | a routine that calls polls where it is entered. Calls are cancellation points (Foundation 8.6), and the polls are also where a worker stops for a collection; the engines polled at loops and before allocations only. A task in a recursion without a loop or a generator therefore had no poll: cancelled, it ran on to its end, and a collection that another worker needed waited for it for as long as the recursion ran (a program hung on that at four workers). Every cycle of calls passes the entry of a routine that calls. A recursion of 330 million calls takes what it took (1.5 s) | landed 9b0d311 |
| X29 | the environ of an enquiry encloses the parts of its choice clause (RR 3.4.2.a). The lowering left the enquiry's environ before the parts, so the compiled engines released the local storage of what the enquiry declares while the parts still used it: `IF INT k := 5; k > 0 THEN INT j := 7; print ((k, j)) FI` printed `7 7` natively and through C (the reference engine `5 7`), and the new test program died with a segmentation fault on both. The environ is now left where the choice clause ends, and the yield of the chosen part is what may not be newer than the environ of the clause (the static pass and the check after the clause; a name of the enquiry as the clause's yield is `W-scope` and fails with `F-scope`). The program generator declares in enquiries now: of 16 such programs 4 differed between the old engines | landed a32e53e |
| X30 | the run-time scope of a routine is that of its necessary environ (RR 7.2.2.c), where that lies in the routine that creates it. A routine value had the age of the frame that created it, so a routine text that left the block it depended on drew the warning `W-scope`, passed the dynamic check, and ran on storage that had been released (6 on the compiled engines where the reference engine printed 60); the environ of a loop's control (RR 3.5.2 Step 1), a conformity alternative and a clause that only has labels had no run-time identity at all. A new IR operation, `env`, yields the age of the current environ or a fresh one; the lowering keeps the age of an environ in a slot where a routine text needs it and the current environ is not it, and gives an environ without a bracket a fresh age (nothing else changes there: local generators keep the scope and the storage of the local environ). `closure` and `check yield` name the age. Four programs that left their environ now fail with `F-scope` on every engine; `tests/run/routinescope.a68` holds the legal cases | landed 782ce51 |
| X31 | a routine value carries the frame of its necessary environ (RR 5.4.1.2). Its static link was the frame of the routine that made it, through which it reached every outer declaration: a routine that left that routine legally (`PROC make = (INT n) PROC (INT) INT: (INT a) INT: a + base`, the result called after other calls) died on both compiled engines, and the reference engine refused some such programs with `F-scope`. A routine text is now the child of the routine that owns its necessary environ, or of the program or module when it needs nothing local, and is handed that frame; its scope is the age of that environ. The static pass counts the bounds of the modes an actual declarer names among what a routine text needs. Inside the body of a task, a PAR unit or a format the body's frame stays the limit. `tests/run/routinelink.a68` (Algol 68 Genie agrees on its Report part); a declaration reached outside the chain is the compile-time fault `E-IR-4` | landed d4ec26a |
| X32 | the coercions of an enclosed clause are those of its yields (RR 3.1.1.a, 3.2.1.a, 3.4.1.d). Where the mode of a clause is not required beforehand (the primary of a call, an operand, the enquiry of a brief or a conformity clause) the coercer settled the clause's balance and recorded the dereferencing or deproceduring that followed at the clause's node: the name of a variable of the clause left its block before it was dereferenced, and `(BEGIN PROC (INT) INT h := ...; h END) (10)` or `(BEGIN INT k := 5; k END) + 1` with a routine inside failed with `F-scope`, where Algol 68 Genie runs them. A pass at the end of the coercer hands such a list to the alternatives of the clause's balance, to a fixed point; a skip or a jump takes the mode. The dumps of 247 of 1883 programs differ, by the place of a `deref` only (the enquiry `CASE u IN` of a variable is the common case); no IR golden changes | landed fe20a5f |
| X33 | a routine variable in a void position is called (RR 6.7.1). Voiding deprocedures an identifier, a call or another MORF until its mode is NONPROC, and a name that refers to a routine without parameters is not NONPROC; the coercer called a routine only where the identifier was ascribed the routine itself. `PROC VOID step := ...; step;` did nothing on every engine (Algol 68 Genie calls it; found by the review of X29 to X32). The voiding now dereferences and calls; assignations and the other COMORFs are voided as they stand. `tests/run/voidproc.a68`; the coercion dumps of 10 of 1919 programs differ, each by the added steps | landed bf32759 |
| X34 | a future has the scope of what it holds, and its body is no child of its creator (Foundation 2.13.8, 5.8). The engines gave a future the scope of the creating environ and made its body a child of the creating routine: `PROC start = (INT n) FUT INT: ASYNC (times (n, 7))` failed with `F-scope`, as did a future that left a block or was assigned from a loop with a declaration to a name outside; a future left unawaited walked the frame of its creator, which had returned, to reach the standard environment; and the result of a task was not looked at (a routine made over what a future, a `DPAR` unit or a `DPAR FOR` body holds was called after the task's frame had gone: 6, 96337140042043 and 103048015358177 on the three engines). Every free identifier of a body is a value the body holds, so the body of a future is a child of the program or its module; the future's scope is the newest among the values it holds, at run time and for the static pass; the result of a future may not be newer than the future, the value of a `DPAR` and a `DPAR FOR` not newer than the environ the construct stands in. `tests/run/futurescope.a68`, `futurebody.a68`, `futureundef.a68`, `futureunits.a68`, `fail_scope_future`, `fail_scope_result`, `fail_scope_dpar`, `fail_scope_dpar_for`, `fail_unit_text`. An independent review (540 generated legal programs, 290 violating ones, 32 configurations each) found no fault in the change itself and four around it, of which the slice closes two: a unit of a `DPAR` that is an `ASYNC` clause, a `DPAR` or a `DPAR FOR` whose body declares something was an internal fault, and a choice between a local routine and one that needs nothing was called local for certain (`W-scope` on a program that takes the other alternative) | landed d5a02b3 |
| X36 | the parser refuses a declaration after a label of the same serial clause (RR 3.2.1.b: the declarations of a series come before its first label). It accepted `again: n +:= 1; INT twice = 2 * n; ...`, which Algol 68 Genie refuses, and five of our own test texts were written that way; they are rewritten (what follows the label goes into a clause of its own, or the label into one), and GCC's error test for the rule is refused now. `E-SYN-35`, once a clause. `tests/syntax/label_decl.a68`, `tests/run/labels.a68` | landed e69af02 |
| X37 | NIL in a balance (RR 5.2.4.1.a: a nihil is a strong reference to MODE). Where the coercions of a clause are handed to its alternatives (X32), NIL kept the mode of the name beside it and took the dereferencing that followed: `(c | p | NIL) (3)` was accepted and came out as a fault of the IR, and `(c | ri | NIL) IS r` with a name of a name dereferenced NIL at run time where the Report makes it the nil name of `r`'s mode. Now NIL takes the clause's mode while that is a name's, and a value wanted of it is `E-MODE-134`. The reference interpreter died on a slice or a selection of a nil name (the compiled engines reported it). `tests/run/nilbalance.a68` (the same output as Algol 68 Genie), `tests/run/fail_nil_slice.a68`, `tests/coerce/nil_value.a68`; the coercion dumps of 1984 other programs are unchanged | landed 470264c |
| X38 | the IR dump no longer copies the symbol row for every instruction. `dump_instr` handed the symbols it holds as a name to the speller of modes, whose parameter was a value: the row was dereferenced, that is copied, once an instruction, 224 000 times for the compiler. The dump the fixpoints compare took 47 s and 167 GiB under stage 0 (67 s and 191 GiB under the C-built stage 1) to write 23 MB; it takes 4 s and 9 GiB, byte for byte the same. Found by the review of the validation checks (2026-11-11): the two dumps were 25 of the 32 minutes of each fixpoint. The speller reaches the symbols through a routine now (`spell` for a value, `spell_named` for a name); the coercion and identification dumps use the name too | landed 634b50b |
| V1 | the checks themselves, after a review of them for what could run in parallel (2026-11-11). Defects: `check-purity` rewrote `src/sema/primitives.a68` and `doc/purity.md` with their own text, so that the next `make` rebuilt the compiler, the runtime and stage 1 in the middle of every validation (the check now generates beside the tests and compares); the fixpoint checker passed a source whose two IR dumps failed alike (every compile must succeed now); the module list was copied by hand into the self check and had lost `rt/core/realmathl.a68` (`make print-modules` is the one list); five check tools had no time limit (`tests/tools/limited.py`); the math check wrote its generated program into the tree; four tests shared scratch files of fixed names (every run has its own `TMPDIR`: two loops of 100 runs at once, none wrong). Speed: the corpus sweeps of the front-end tools run their 888 files with jobs (144 s to 10 s each, the same output), two allow-listed programs that never end are no longer run (`!` in the allow list; 6 minutes of waiting), the fixpoint checker compiles several sources at once, the determinism suite its four programs. `make check` takes 5 min 20 s where it took 23, a fixpoint 2 minutes where it took 32 (X38), and a slice's whole validation, in two lanes, 9 minutes where it took 98 | landed e405867 |
| X22 | modules found by their names (`spec/modules.md` §6, the packaging of the library). A library reached a program only as a prelude named on the command line, and an `ACCESS` of a module that was not there was no error of its own. The linker now looks for a module that a unit accesses and no unit defines: the file `name.a68` or `name.a68.md` that defines it, in the working directory, the program's directory, the directories of `-I`/`-L` and of `PA68_LIB`, and the library beside the prelude; a module found is placed before its first accessor and after the modules it accesses. `E-MOD-2` for a module nobody defines (with the directories searched), `E-MOD-8` for a cycle. Every tool that reads a program does it, the interactive engine at every input (it counts the units it has run instead of assuming their places). The library tests name no library file any more; `tests/mod` | landed f828281 |
| X23 | a compiler built through the C backend could emit no native code: since the style review the native emitter called two of its routines before their declarations were elaborated. GNU Algol 68 and the native backend tolerate that; the C backend and the reference engine report an undefined value, and no check ran that combination, since both fixpoints compared C text and IR dumps only. The two routines stand before their use now; the fixpoint check compares the native text too (stage 0 against each stage-1 compiler, for every driver); and `make check-self` runs a checker over every module, driver and library that finds an application elaborated before its declaration, directly or through the routines a phrase calls (`tests/tools/forward-use.py`; these two places were the only ones) | landed 8d4b214 |
| X24 | the platform record: the standard prelude holds what the machine reports about its memory system as a value, `pa68_platform` (the cache line, the data caches of three levels and how many processors share one, the processors on line), read from the system when the prelude is elaborated and the generic processor's values where nothing is reported. It is the basic tune-in of a program (decided 2026-11-10): no tune file, nothing measured, about sixty microseconds of a start; the text that reads it is PA/68, so the engines agree on it, and being a value it is readable in `PURE` routines and deterministic bodies. For the library's kernels, which decide by size how to work | landed 78a26e4 |
| LANG | `language-algol-68`, since 2026-11-11 a repository of its own (github.com/bojingler/language-algol-68; it began here as a directory): an ALGOL 68 package for Atom and Pulsar (the grammar `source.algol68` for UPPER stropping, the module facility and the parallel extensions; a grammar for the Markdown source form; fenced `algol68` blocks in Markdown documents; 40 snippets; settings for comments, indentation and folding) whose grammar is of the kind GitHub's Linguist takes. Tested on two tokenizers (`vscode-textmate` and Atom's `first-mate`): 63 cases with 487 scope assertions, every sample compared character by character with a scanner written by hand, every regular expression compiled in Oniguruma and PCRE, and the grammar compared token by token with the compiler's lexer (`test/lexer-diff.js`). Version 0.2.0 there (2026-11-11) reads both ways of writing the bold words, capitals and reserved words in small letters, decided for each file by its first line that begins with a reserved word (77 cases, 605 assertions; of 1,091 files of known stropping 4 are read wrongly). The repository is public since 2026-11-11. Not yet loaded in an editor; no check of the compiler reads it | landed 57926a3, moved out f95484f |

## Next

- A defect in what has landed, found 2026-11-11: a future that is left unawaited runs on after the
  environ that created it has ended. Since X34 its body reaches nothing of that environ by itself; what is left
  is a future that *holds* a routine local to its creator (it has that routine's scope, cannot be awaited
  outside, and calls through the frame of a routine that has returned: the program dies at four workers and
  more on both compiled engines). A first correction (stop the futures an environ leaves behind and wait for
  them) did not pass its review. The correction planned now is the specification's own (6.2.2): a pure routine
  text creates a routine value with a frozen environment, the values it applies held in a record of its own
  and not reached through the frame of its maker; then nothing a task holds points into a frame, a future left
  behind runs on harmlessly, and the scope checks stay what they are, semantics. Only a text that applies
  something of a routine or a body needs the record; those at the outer level of a program or a module stay as
  they are.
- What X34 leaves, each stricter than the specification or a defect it did not make. A routine made in a body
  over values the body holds cannot leave the body (`F-scope`; the frozen environment makes it safe, the rule is
  then to be decided with 5.3.2b). A unit of a `DPAR` that is itself a routine text is refused (`E-IR-5`: the
  unit's routine and the text's would be one; it ran to 0 on the reference engine and died on the compiled ones;
  write the unit as a clause that declares the routine). From the review of X34 (2026-11-11), all older than it:
  a routine text inside a body that applies a declaration of a module, or of an earlier input of a session, is an
  internal fault (`E-IR-4`: the body holds the value, the text is taken to need nothing), so a library routine
  cannot be applied in a routine text inside a body; the future left behind that holds a local routine dies at
  two workers already when its creator is a task, and where such a future is refused with `F-scope` its body may
  have started on another worker, so that a few runs in a hundred end with a crash after the diagnostic. The
  frozen environment is the answer to all of these.
- Also from that review, in the interactive engine and the C path: under `pa68i --native` an `INT` identity of
  one input reads 0 in later inputs (`INT base = 10`, then `base` prints `+0`; variables and identities of other
  modes are right); `pa68i` prints an earlier input's warnings again with every later input; `pa68cc --opt` does
  not compile a task that holds a future it never reads once the optimiser is through (a C error); and the
  collector's stress mode on the native engine takes minutes for a program of tasks that the C path runs in 0.04 s.
- The optimiser's deferred items, each with its measurements: escape analysis, chunking and SIMD
  under the floating-point policy, atomic elision. Measured 2026-11-10: with a body of two
  operations the library's `map_real` and `sum_real` cost 44 ns an element against 5.5 ns for a
  loop, and do not catch up at 16 workers. X12 halved the map, X18 made a chunk one routine and
  X19 wrote out the leaves of the reduction; the cost of a call comes next (a routine named in a
  body is a captured value there, so its call is not direct yet).
- Found while reworking the queue, not done: the chunks of a loop are not split again when its
  iterations turn out uneven after the measuring; a cancelled task that is running, in place, a
  future created outside the cancelled part ends only when that future does.
- Futures that nothing can reach any more (8.6 b): a queued future is a root today, so a program
  that drops futures unawaited has them run all the same, and since idle workers take the oldest
  task of a queue they run before younger children (the fifth review of the pool: 2.2 s against
  0.9 s on its program). The collector could drop such entries and stop such tasks. Also from
  that review: under the collector's stress mode a cancellation that stays outstanding makes every
  poll collect (a test mode, minutes where a tenth of a second does).
- X25, a row taken from a variable only to be passed to a pure routine without a copy: built
  (ten searches of a long text in a variable at 16 workers 0.09 s for 0.54 s), reviewed, withdrawn.
  The review showed four ways in which the copy could be told from the variable's storage: an
  operation of the prelude that writes through a name was taken for one that does not; a future
  the routine leaves behind acts on what the caller writes afterwards (a correct program died);
  and two gaps of the purity checks (modules not checked, closed by X26; the bounds of modes
  declared outside, closed by X27) made "pure" something the front end did not establish. It
  needs operations judged by the modes of their operands, and no future outliving the call that
  holds a lent row.
- From the review of X29 to X32 (2026-11-11), old defects left open. A format text that leaves the environ of
  its dynamic replicators (`PROC make = (INT width) FORMAT: $n (width) d, l$`) draws `W-scope` and then behaves
  differently on each engine: the routines of a format's units are primal because the file table keeps formats
  (the Report gives the name that holds an associated format the format's own scope, RR 10.3.5.k); they need the
  scope of their environ and the file table a format counted as primal, as it has for event routines. A mode
  whose bound is a clause that declares or holds a loop, applied in a routine nested in the declaring one, is an
  internal fault (`E-IR-4`; an IR fault before): the bound's clause is lowered again where the mode is applied,
  with the slots of its first lowering. `kept := $n (n) d, l$` for a `FORMAT` variable fails with `F-bounds`. The
  parser rejects a declaration in the clause of a dynamic replicator.
- A diagnostic of the compiler for an application that is elaborated before its declaration (now a
  checker beside the compiler, X23; the engines differ on such a program: the reference engine and
  the C backend fail, the native backend runs it), and the reference engine's failure class for it.
- What a program's start costs. Measured 2026-11-11 on a program that prints one line: 2.2 ms
  (a trivial process 0.2 ms), 1.2 ms of it in the program and 1.0 ms in the system for 1230 page
  faults; the executable is 13 MB, since the whole standard prelude is compiled into every program
  and elaborated at its start. Leaving out what a program does not use, and a start that touches
  less, are the levers; the test suites start tens of thousands of programs.
- `language-algol-68` (its own repository, public): a first load in Pulsar or Atom (the tests run on the
  tokenizers outside the editor). The proposal to GitHub's Linguist is prepared and not submitted: the grammars
  pass Linguist's own compiler without an error or a warning, the entry in `languages.yml`, the heuristic for the
  shared extension `.a68` and the samples are on a local branch; it is submitted when this repository is public,
  since the package refers to it.
- The nightly matrix as the standing gate (`make nightly`, `tests/tools/matrix.py`); new language
  constructs go into the program generator as well as into the tests.
- The foreign-interface chapter (`spec/foreign_interface.md`) as a revision candidate of the
  Foundation Specification.
- The Standard Library Corpus (decided 2026-11-10): a library of PA/68 text of our own, reached
  through an `ACCESS` declaration and never linked implicitly, with the C library as the map of
  what to offer and not as its implementation. Its routines choose serial, parallel or concurrent
  execution from the size and shape of their arguments; those that gain from the parallel
  extensions come first. Begun with the kernels for searching and counting and the texts built on
  them (SL1). Next in it: the texts that build texts (`split`, `lines`, `words`, `join`,
  `replace`, `translate`, upper and lower case, which need the Unicode tables), the same searches
  for rows of other modes (one text per kernel, written out per element mode as the prelude is),
  sorting and searching sorted rows, POSIX patterns, the encodings. With it every operator and
  standard function for the double-double types of the math modules.
- What the kernels' piece routines cost: the plain loop over characters takes 2 ns a character
  (a bounds check and a load each); the vector forms belong to the optimiser's deferred items.

## How a change lands

A slice is built on a worktree of the last commit, verified there (style, goldens, corpora, the
A/B against the previous build, `make check`, both fixpoints, a fuzz run), applied to the
repository and verified again before it is committed and pushed. The refactorings of the style
review change spelling, never elaboration: their emitted text is byte-identical before and after.
A restyle of the prelude text itself renumbers the IR goldens (identical once every number is masked)
and is verified by the fixpoints and the full check instead; `make check-prelude` guards that the
generated prelude is the regeneration of its sources.
