# PA/68 roadmap

*ALGOL 68 is dead. And we have killed it, with our compilers that were never finished.*

What comes next, and by what the releases are reached (last update 2026-12-11). What has landed is in
`CHANGELOG.md`, the long account of each change in its commit message. The normative basis is the Foundation
Specification in `spec/`; the implementation documents are in `doc/`; the checks that gate every commit are in
`doc/validation.md`.

## Where the project stands

PA/68 is self-hosting: stage 0 is compiled by GNU Algol 68, stage 1 by stage 0, and stage 1 reproduces itself through
both compiled paths (`make stage1 check-fixpoint`, `make stage1-c check-fixpoint-c`). Four engines run one typed IR
and agree on every test program and corpus, and with Algol 68 Genie and GNU Algol 68 on generated programs; the 190
programs of the MC ALGOL 68 Test Set are checked against a table of outcomes (`tests/mcts/expect.txt`). Modules are
compiled separately with interface files (0.3.0); the runtime and the native code use the processor's vector units,
and `VEC` storage can lie with simulated devices that compute whole rows (0.4.0) and with OpenCL's and CUDA's devices,
placed by a scheduler of shared memory, a computation divided with the host's workers (0.5.0). The whole check takes
about seventeen minutes, a validation about half an hour (`doc/validation.md`).

## Releases and version numbers

The project has reached Alpha, `0.1.0` (2026-11-27), and released `0.2.0` (2026-11-28), `0.3.0` (2026-11-29),
`0.4.0` (2026-12-01) and `0.5.0` (2026-12-06).
From here to a first release it passes two more stages, each with the conditions that close it (decided 2026-11-11):

| Stage | Means | Reached when |
|---|---|---|
| Alpha, `0.1.0` (reached 2026-11-27) | the first numbered state: what the tools accept is sound as far as we know, and a build can be named | the soundness corrections under way have landed; `make nightly` is the standing gate; the tools install into a prefix (`make install`) and answer `--version` |
| Beta 1, `1.0.0-beta.1` | the language is closed and sound: a program that is accepted keeps its meaning from here on | every construct of the Foundation Specification is implemented or excluded by name in a conformance statement; the foreign interface (`NEST C`) and modules with visibility through `ACCESS` alone and interface files are there; the third generator `VEC` is there, with its layer for the libraries of graphics processors (equal to `HEAP` where none is attached) and vector instructions for arithmetic on rows; no soundness defect of the deterministic extensions is known, and an independent review of the front end's rules has confirmed it; the diagnostic codes are frozen; the nightly matrix has been clean for fourteen nights in a row with no disagreement between the engines |
| Beta 2, `1.0.0-beta.2` | the toolchain stands on its own: someone outside the project installs it, writes programs and reports against a version | the first complete cut of the standard library, with a mathematical library of our own and the double-double operators; the bootstrap needs a C compiler only (a snapshot of stage 1 as C text), no longer GNU Algol 68; one driver with stable options and the users' documentation; the repository is public, with a changelog and the issues open; a published performance baseline gates regressions |
| `1.0.0` | the promise of stability | release candidates without a finding; a second target passes the matrix |

Version numbers follow semantic versioning. Below `1.0.0` the second number rises with everything that changes what a
program means or what the tools accept, the third with corrections. The number is written once, in
`src/sysio/sysio.a68` (`pa68_version`; `make version` prints it), and every tool answers `--version` with its name,
that number and the release of the Foundation Specification it implements (`make check-version`). A number that ends
in `-dev` is the state of development towards that release; such a build is identified by its commit. A release is
made only from a commit that has passed the whole matrix, is tagged `vX.Y.Z` on the commit that carries its number,
and is prepared on GitHub as a draft with its notes and a package of `make install` for x86-64 GNU/Linux, built from
the tag in a fresh build that passed the whole check; publishing it is the owner's step. From 0.4.0 on the packages
are built for x86-64-v4 (AVX-512), and the sources also bootstrap for x86-64-v3 and the plain x86-64 (`PA68_MARCH`,
decision D105).

## Next

### Release 0.6.0 (next)

- Release 0.5.0 is made (2026-12-06; `CHANGELOG.md` has its changes). 0.6.0: the device emitters, the precision of
  every mode on devices, several devices and their scheduler (the item of `VEC` below).

### `VEC` towards Beta 1 (decisions D87 to D90; `spec/vec.md`)

- `VEC` yields a name with the scope of a heap name and means what `HEAP` means; without a library attached it is
  `HEAP` and nothing is loaded. Seamless: a program's values (bit for bit), failures and output never depend on what
  is attached; a device computes only what it computes exactly as the engines do; a library, a device or a driver that
  fails is the layer's, and the work is done on the processor. The one exception: a device lost while it held the only
  copy of values in shared memory ends the program with `F-resource-exhaustion`.
- `VEC` storage lies in memory the device and the program share where a device verifies it, placed at run time by a
  scheduler of shared memory from the device facts that `pa68devices` measures and what the compiler hands it of each
  site; the memory a program may take is `--vec-memory`. On a device run the library's whole-row operations and the
  bodies of pure `DPAR FOR` loops, as PTX and OpenCL C that the compiler writes and the driver compiles at run time;
  which bodies a device can run is decided (V7a, `doc/ir.md`) and the layer runs them behind the host's measured first
  chunk where a device takes them (V7b), by their OpenCL C text on OpenCL devices (V7c); the PTX emitter (V7d) and
  generated programs (V7e) are to come; `LONG REAL` stays on the processor before
  Beta 1; the reference interpreter never uses a device. The scheduler divides one computation between the devices and
  the processor's idle workers so that they finish together, at nodes of the library's trees for reductions.
- OpenCL's fine-grained shared memory as a domain, and bodies through SVM, wait for a device that offers it here: POCL
  has no checksummed item in `contrib/download_prerequisites`, and conda-forge's packages of it do not load as fetched;
  a build of POCL of our own is a slice.
- CUDA's `where` and `advise` are not given: the driver tells no residency, and a one-sided answer fails under advice
  and races; a sound minimal `where` would need a net gain on the cost shapes in `doc/vec.md`. CUDA's managed memory
  keeps the conservative loss rule (every block in use counts as lost), `resident` answers 0, `fill` is the host's
  `memset` and a free discards nothing.
- Co-execution with the host's workers divides no computation cut into pieces and none for a device with memory of
  its own, nor, in shared memory, a map over a trim of a row (no granule boundary common to its operands and result);
  with every processor taken a division of an offer of about a millisecond loses to the host alone, and nothing
  bounds that.
- The division's own cost on a device is not among the facts: `rate.split_lat` is the host's (0 to 7 µs measured
  here), where P9 measured about 0.25 ms on the RTX 4090.
- The offer's model decides each offer alone: a row that nothing touches between offers stays on the host where one
  offer does not pay its move, and on the RTX 4090 the device alone then takes two thirds of the model's run (the map
  and the sum of `coexec-check.py --cuda`, rows still); the table of sites knows the consumer's loop.
- A row of a site with a consumer on a device lies in CUDA's managed memory also where the model gives the host the
  work: the host's map over it takes 5 to 10 per cent longer than over the heap.
- The return rule weighs a move home against the host's faults by the device facts, which lack what a host's fault on
  a granule the device holds costs (`shared.host_fault_lat`, `shared.host_fault_bytes`; X199 measured them with `nsys`:
  about 25 µs and a granule of 64 KiB a fault alone, `doc/vec.md`): the verification is to measure them for a device's
  record, with the item that gives CUDA advice, which also models in the sim that the device keeps a copy advised while it held it
  alone. The kept part of a computation beyond the budget holds a map's result's leading granules, which the host's
  reads of the result fault home: a rule that keeps operands before results is to be weighed (`doc/vec.md` has the
  figures).
- The CUDA Toolkit as a judge (X199) does not reach the OpenCL C kernels (compiled at run time by NVIDIA's OpenCL) nor
  the driver double's own definitions of the entries (`tests/native/fakecuda.c`, with types of its own).
- The scheduler's log (the review of X196): a writer that blocks inside the scheduler's lock (a log on a pipe nobody
  reads) holds the layer's verbose report at the program's end, which waits for that lock, on the build before too; and
  sched-check disagrees with the scheduler's rules about once in a thousand runs of losses and stops (`settled k=...:
  the rules unpin unit ... first`), before X196 as well: not narrowed yet.
- Bodies of `DPAR FOR` loops on a device (V7b): a body reads every captured row whole into the working set (no
  analysis of subscripts), and a working set beyond the budget sends the body to the host (no pieces). A launch given
  up keeps what it reads until its device ends it and writes a row the program no longer holds. On a device with memory
  of its own every captured row is copied whole at every launch, and a body whose instruction OPENCLC has no form for
  has no text (none of the tests has one). A program with such a loop attaches the devices of its list at its start,
  also where it never offers a body (`doc/vec.md`, "What a program sees").
- 0.6.0: the device emitters, the precision of every mode on devices, several devices and their scheduler; then Beta
  1. After 1.0.0: HIP, Level Zero, Metal; ports to Windows and macOS are earmarks, not scheduled.

### What else Beta 1 needs

- No soundness defect of the deterministic extensions known, confirmed by an independent review of the front end's
  rules (a first review, 2026-12-11, found the standard environment's routines as values in bodies: X204; a second,
  2026-12-12, behind the repairs, found no soundness defect: its findings are X209 and two lines below).
- The diagnostic codes frozen (`doc/diagnostics.md`; not yet).
- Fourteen clean nights in a row of the nightly matrix (it runs behind each day's landings, D82).

## Open items, by area

One to three lines each, what is open and where its details are. What has been done is in `CHANGELOG.md`.

### Language and front end

- `AWAIT` of a future that was never assigned yields 0 (an empty row) on every engine, where a call of a routine never
  assigned is `F-undefined-value` (the Beta 1 review's finding 2): a slice of the runtime and the reference engine.
- In a deterministic body a call through a row or field variable of the body's own (`rs[1]` of `[2] PROC INT rs`
  deprocedured, `g OF h` of a structure variable) is taken, where the same call through a row identity (`[] PROC INT rs =
  (...)`) is `E-EFF-4`: the two should agree, and either is safe (nothing the body did not make can be in the variable).
- `PAR` takes a single unit or a series in its parentheses without a word (`PAR (a; b)`); the Report's parallel clause is
  a collateral clause of two units or more (RR 3.3.1). `DPAR` is refused so since X204 (`E-SYN-57`).
- One refusal said twice: a cast of an ineligible routine (`PROC REAL (random)`) inside a body draws X204's message
  twice, and a value in the bound of a mode declared outside a body is reported once for every application.
- Inside a bound of a mode declared outside a body, walked as the body's text, a call whose primary is no identifier
  is `E-EFF-4` whatever it yields (`(c | psq | pcu) (x)` of pure routines), where elsewhere it is judged by its yields
  (X209). An element of a row value as the primary (`fs[1] (16.0)`) stays `E-EFF-4` where `PROC h = fs[1]; h (16.0)` runs.
- A routine text in parentheses or in a display where a `PURE PROC` is required is `E-MODE-3`: legal programs refused.
- A generator before an identity declaration is taken and goes nowhere (`LOC INT x = 3`, `HEAP PROC f = (INT y) INT: y`;
  Algol 68 Genie refuses it, RR 4.4.1.a has no generator there): a refusal of the parser, after a survey.
- A packet compiled apart writes an identity whose source is a cast of a routine (`PROC (INT) INT c = PROC (INT) INT (sq)`)
  as a hole: compiled whole, the optimiser puts the routine in place where an accessor of the interface calls it, so
  `interface-check` differs (`tests/sep/second_names_cast` runs, under another name than `main.a68`).
- `E-EFF-2` at its edges: an `INT` united into a union that holds a `FILE` routine is refused, a voided `stand out` in a
  body accepted.
- `W-separator` and `E-SYN-34` contradict each other on `(1, 2;)`.
- The Report profile is a switch for a whole compilation: a unit's own profile (the pragmat `PR profile ... PR`), a
  session in the Report profile and the module facility in it are not there; `E-LEX-1` and `E-MOD-5` (imports across
  profiles) stay unissued until a unit's own profile exists (`spec/manifest.md` section 5).
- `L next random` at the lengths other than the plain one; a uniformly distributed real at FP4 or FP8 below 1 needs a
  design first.
- `--fold-sizes` folds declarers and denotations; identifiers of the standard environment with more sizes
  (`long long long max int`) stay undeclared, and an interface does not record the switch.
- A formal declarer inside a routine mode or a union is kept as written, where RR 4.6.1.b deflexes it
  (`PROC (STRING) INT` and `PROC ([] CHAR) INT` are two modes).
- A mode declaration with a formal declarer (`MODE Bag = STRUCT ([] INT items)`, RR 4.2.1.b wants an actual one) is
  accepted; two operators of one range on `UNION (INT, BOOL)` and `UNION (INT, CHAR)` are accepted though RR 7.1.1.k,
  l makes them firmly related.
- A malformed UTF-8 sequence in a source is refused only outside strings and comments (`E-LEX-100`), where manifest
  3.3 makes it a lexical error everywhere: in a comment it passes on both stages; in a string the stage-0 tools report
  the string not closed (`E-LEX-101`) and the stage-1 tools read U+FFFD.
- Companion M's codes for a label or completer in a module's prelude, a declaration in its postlude (`E-MOD-6`) and a
  particular program given with `--prelude` (`E-MOD-11`) are not checked.
- D80: an access clause tests every call before anything is invoked, where LB 3.6.2.b takes a later call's indication
  only behind the earlier calls' invocations.
- A mode whose bound applies the mode again is a routine whatever branch is taken: refused in bodies (`E-EFF-4`) and
  in separately compiled modules (`E-MOD-21`), and applied before its declaration it fails (D80); making routine
  bounds at the beginning of their range would lift the last.
- A mode whose bound declares, loops, generates locally, holds a routine text or applies its own mode again, declared
  outside an `ASYNC` body or a pure text and applied inside, is refused (`E-EFF-4`: it needs a copy of the bound's
  routine inside the body); a `DPAR` unit that is a routine text, rowed where rows of pure routines are wanted, is
  `E-MODE-110`.
- A chain of structure modes, each holding a name of the next, costs a native compilation about 12 MB a mode (2.5 GB
  for 200, 12 GB for 1000).
- The identification compares every two operators of one symbol in a range (`E-ID-7`: one operator declared for 12 000
  operand modes takes the bootstrap stage's front end 3.5 s, for 3 000 0.4 s; `doc/validation.md`).

### Modules (`spec/modules.md` section 10 has the list)

- `E-MOD-14` where an access clause invokes in the text of a parallel clause's constituent, or directly in a format
  text or a bound; on the stack, a mode whose bound is a routine applied in another stack module, and a routine text
  over what a stack module takes from its invoker, which gets the scope of that module's invocation.
- `E-MOD-15` for a module declared in a range of a session's input or of a module compiled for itself, and for a
  packet that publicizes a module, used in a session. Two packets that refer to each other without a cycle of heads
  are `E-MOD-8`.
- Separate compilation: the stack form across objects, a module that a separately compiled module publicizes and a
  carried mode with a routine bound (`E-MOD-21`), the library installed as objects, interfaces inside objects,
  archives and the module map, imposed interfaces, trust records; two modules whose keys share a number are refused
  (`E-MOD-20`); the positions of a carried text read from the object, so that lines inserted above it need not change
  the digest.
- An interface carries what a carried text only spells (a parameter, a local or a selector of a private tag): the
  closure of what is carried goes by spelling; `E-MOD-21` for a declaration a jump of the prelude passes over goes by
  identification (X202). A later input of a session gets no `W-before` for an earlier input's jump.
- D80 while a prelude is still being elaborated: a module invoked through a head whose definition its module's prelude
  has not reached yet (that prelude invoked the clause's module first) fails with `F-undefined-value` "calling an
  undefined routine", not the named failure of `spec/modules.md` 10: `early_tests` passes over a head's call whose
  mark is out of reach (the review of X208, `build/validation/x208/review/work/hand/d80`).
- A mode declared in the enclosed clause of an access clause hides a module of that word for the nodes (`E-MOD-19`)
  but not for the tokens, so the hidden module's operators are still read there.
- The library's hints for undeclared names: none for operators, none for modules in Markdown form or a directory
  without an index, none where a module is found as an interface.
- What the generators of module programs do not make yet (`doc/validation.md`): a jump into a finished prelude, a
  module and a mode of one word revealed by two modules of one revelation, a packet that begins with a pragmat, modes
  whose bounds stack modules hand on, semaphores among invoking constituents, `E-MOD-14` and `E-IR-7`, sessions.

### Transput

- Formats: a picture a flush takes ahead calls its routines at the end of the call, not with the next value; a choice
  picture's own insertion and a format pattern's trailing insertion are staticized earlier than the Report does
  (`doc/transput.md`).
- Under a format a character is written where its line has ended and the line-end routine did not mend it, and the
  formatless `put` writes a number wider than a line behind a hundred newlines: the Report's `put char` and `put` are
  undefined there (RR 10.3.3.1.a, b; spread 084).
- An event routine that yields true without mending: the Report never ends; PA/68 gives up (after one call in a call
  of `check pos`, after 100 elsewhere) and goes on at a line, page or logical end, and fails at the physical end.
  Whether giving up should fail everywhere is the owner's question.
- Three differences from the Report's routines: `pa68_ahead` takes a place of a memory book behind a line written past
  its end as good; `space`, `newline` or `newpage` right after `reset` or `open` take the file as written; in read
  mood `newline` or `newpage` on the logical end's line or page calls the logical-file-end routine only at the next
  read.
- The reference interpreter's reads of a pipe or a terminal hold the other constituents of a parallel clause; at the
  first stage it reads a byte a system call.
- An event routine or a format a file keeps that jumps to a label of a clause of labels that has ended, while the code
  around it still runs, goes back into the clause on every engine: the clause has no bracket, and the witness of D74
  takes it as alive.
- The prelude's tables of files and views never shrink (a `FILE` is an index the collector does not follow).
- A line that a stream fetches is made twice (about 3 % of a line read); the runtime core's limb loops take 3 ns a
  limb.

### Native emitter and optimiser

- Deferred optimisations: escape analysis, chunking under the floating-point policy, atomic elision.
- No code is moved out of a loop: D80's test of a mark (X140, X202: a declaration a jump passes over) is taken at
  every turn: a loop that only reads such a value takes 1.8 times the same loop without the jump natively with
  `--opt`, one that calls a routine of a packet 1.96 times through C (`doc/native.md`, "What a jump in a prelude costs").
- A routine not known at the call (a variable, a frozen environment, longer than the inliner copies) is called for
  every element of a map or pair of a reduction; a reduction with a routine cuts its tasks at a fixed 1024 elements; a
  scan or a sort pays a call or an addition at every node (`doc/libraries.md` has the figures); a `DPAR` costs about a
  microsecond, a `DPAR FOR` over one element 250 ns.
- Texts put in place at different calls do not share places; slots of a routine put in place stay in the frame;
  declaration slots of ranges that exclude each other do not share a place.
- Frames still large where they are entered often: the native emitter's `emit_hole` (11 KB) and the C emitter's
  `raw_hole` (8.5 KB) are clauses over many alternatives, as the interpreter's `hole` was (`doc/native.md`, "What a
  frame costs").
- The interpreter an installation ships (stage 1, D108) takes 1.16 times the stage-0 interpreter's time over the run
  tests (the median) and five times on a long interpreted loop, about 54 ns an interpreted instruction where stage 0's
  takes 8; through C it takes 0.6 of the native time (`doc/native.md`, "What the interpreter an installation ships
  pays"): what is left is the code PA/68 writes, the next four items.
- A routine entered clears the cells of its frame that may point (most temporaries are names: a selection through a
  name, a row's descriptor), links the collector's chain and counts an environ's age: a sixth of the samples of an
  interpreted loop are prologues.
- A structure given as a value parameter is copied twice, onto the caller's stack and into the callee's frame (two
  values of 32 bytes for every handler of a hole of the interpreter). A copy is written a word a line: a program of ten
  lines that hands a structure of 2 MiB on is 2.2 million lines of native text, and the stage-0 compiler takes 5 GB for
  it (10 GB and more than 256 MiB of stack where a unit of a `DPAR` takes it: `tests/limits/recursion_frame_*.a68`).
- A field of an element of a row value copies the whole element first (`op OF instrs[pc]` in the interpreter's `step`:
  48 bytes); a row of an enclosing routine that is read copies its 40-byte descriptor into the frame.
- Small routines called from many places are put in place only within `inline-growth` (the interpreter's `int_of`
  stays a call in its handlers).
- The prologue: candidates for frames of four kilobytes and more (a branch on the stack's depth), routine entries not
  aligned (a prologue's length moves the code behind it).
- A short loop takes 4 to 9 % more where the program's frame lands on the same low twelve bits as the rows it walks
  (a cost of placement, no code).
- The padding of a structure copied to the stack for a C call is cleared by narrow stores, which stall the callee's
  load (a loop of calls with a 40-byte structure 21 % faster with a masked copy).
- Each instruction's comment in the native text is put together from strings with the unit's path (up to 7 % of a
  compilation); the emitter's `line` costs about 150 instructions a character copied.
- A row declared in a routine gets its zero pattern by a call of `pa_init_d` at every entry, reached or not: one store
  per dimension in place would do. `ROWS`'s operators under `--opt` pay it (`tests/tools/readycost-check.py`).
- Zeroing by `xor` makes the text 1 % smaller and nothing faster here: to fold into the next change that touches those
  handlers, with a check that no zeroing `xor` stands between a flag's writer and its reader.
- Maps (`doc/native.md`, "Packed loops"): other element modes, a subscript of the control plus a constant, wider
  stores, the real check by masks (measured, no gain); `map_classes` counts integral constant subscripts against the
  eleven vector values, so such a map is missed.
- `REAL` homes (`doc/native.md`, "REAL homes"): integral values, and values that another routine reaches, stay in
  memory.
- A `LONG REAL` denotation is written into the native text as its digits (`.tfloat`), which the assembler converts,
  and at a tie of the x87 format not to the even neighbour: `LONG 18446744073709551615.5` is 2^64 - 1 natively, 2^64
  through C and on the stage-1 interpreter.
- `ENTIER` and `ROUND` of a real beyond the integers branch to the routine's cold part: a loop over such reals with
  random signs, or mixed with reals in range, pays the mispredicted branch (natively up to 4 times 0.4.0's, through C
  up to 7: `doc/native.md`, "`ENTIER` and `ROUND` in place"); through C with `--opt` a tight loop within the integers
  takes 1.2 times. No correct form without the branch was found that costs nothing in range.

### Runtime and collector

- Where the end of a task's stack comes inside the runtime or a foreign function (natively more than 16 KiB below
  the routine that called it; through C anywhere: the probe of a routine's entry cost a recursion through C 3.5 %),
  with a group begun and not joined, or on a helper thread, the program ends (X203b, `doc/native.md`).
- The library's offers go past those 16 KiB: the layer's host part runs the tree kernels (`pa_vec_tree_real*`, 44 KiB of
  frame; `pa_vec_tree_int`, 36 KiB) on the caller's stack, 48 KiB and more below `pa_x_vec_offer` in 27 of 1023 offers
  measured (16 KiB in 25 more): a task whose stack ends there ends the program instead of failing alone.
- A recursion without end through `DPAR` clauses at many workers spends its time in sleeps at joins (a million at
  sixteen workers for 2.3 million tasks: 10.7 s, 33 s at 128) and, while an outcome is outstanding, in polls that are
  each a cancellation test (`doc/native.md`, "The pool's walks over a chain of task records"). A recursion that asks
  less often than every 1024 outcomes fixed walks its chain once at each such asking; an `AWAIT` of a future another
  worker runs walks the awaiting worker's chain (`in_dynamic_chain`); beyond sixteen levels a spawn asks every
  worker's entry of the sleepers' row (`wake_choice`: 160 to 340 steps a spawn at 128 workers).
- Stacks (X210): the reference interpreter counts a `PAR` constituent's calls along the chain also where a task stack
  is asked for, and its thread for a started blocking C call keeps 256 MiB (`STARTED_STACK`, `rt/c/pa68ffi.c`); a
  stage-1 `pa68i` may have made workers for its own compilation before a program asks for its task stack.
- A recursion without an end through `PAR` fills the memory on the native engine (24 GiB in 17 s: every constituent
  has a stack of its own), where the end of a stack should end it.
- A complex division by zero fails on every engine also without the real check (`spec/manifest.md`: `ieee`
  propagates), and a complex result that is not finite is no failure under it.
- Through C (`pa68crun`, with and without `--opt`) a `SHORT REAL` `0.0 ** -1` under the real check is an infinity, on
  every other engine "real overflow".
- A compactor for the heap is earmarked by the owner; it would take a long copy of its own (the pool's workers are
  stopped during a collection).
- The heap's memory (`doc/native.md`, "Where the heap's memory comes from"): the arenas take no huge pages; a large
  block of plain values read before it is written costs two page faults a page; rows taken again are cleared by hand;
  a large block made ready outside the allocator's lock would be 2 times faster at many workers but holds more memory;
  under an address limit a program of mixed sizes is refused earlier; a thread's cache outlives the thread.
- Allocating parallel loops get slower with more workers: at 64 a collection stops and empties every worker's cache
  (1.2 ms where 4 workers take 0.27), and each cache takes the rest of a span of every class it uses (fresh pages,
  system time); `doc/native.md`, "The collector's domains".
- Through C, `pa_x_register_unit` calls `pa_x_pool_collects` though the C path registers no frames: that flag is no
  witness of a collecting program there (the layer of devices must not lean on it).
- The offers of `VEC`: the host's rates are measured once a machine and version, possibly beside other work
  (`host.record`); the simulated device cannot show a C function given storage that another thread's computation moves
  to a device at the same time (`doc/vec.md`).
- Under `PA68_GC=stress` a thread that parks beside a worker collecting at every allocation can wait in `park_end` for
  the worker's whole loop: the mutex goes back to the collector before the woken thread; no fairness there
  (`rt/c/pa68par.c`).
- A future that something reaches but nobody will await still takes idle workers before younger children; a frame slot
  that holds a future keeps it until the routine returns.
- The collector's stress mode on the native engine takes minutes for task programs the C path runs in a tenth of a
  second.
- A compiled session does not give the data stack back after an input that failed (six inputs with a local row of
  200 MB exhaust it); a row too large for the data stack or the system is the allocator's refusal, without a position.
- The library and the prelude at the ends of the integers, for rows with elements: places beside a row's bounds (`UPB
  s + 1`) are no integers for a row that ends at `max int`, so such a text cannot be written, read or associated;
  `KERNELS`'s `first_where` and `last_where` form `hi + 1` and `lo - 1` at such ends.
- The vector kernels (`doc/libraries.md`, "The runtime's vector kernels"): none for products of integers, `SHORT REAL`
  rows and the AVX2 tree's bottom level; copies and fills stay the C library's; a long row at several workers goes to
  the library's loop, natively too, where a kernel alone would be faster up to 2^19 elements at sixteen workers.
- A program's start: the loader and the C library for an executable of 12 MB (0.4 ms where a C program takes 0.2), the
  program's own copy of the prelude (0.17 ms).
- The runtime core's text routines: a comparison takes 52 ns where a C routine takes 25, a concatenation a quarter
  more than it need; a line of five items printed makes seven calls of the system layer, each taking its lock.

### Bootstrap stage

- A text with a byte beyond ASCII is read a byte a system call (the bootstrap compiler's library decodes it).
- A native compilation of a program of one line holds 0.52 GB (`tests/tools/toolcost-check.py`), most of it the
  program and the passes' results handed on as values (copied under the bootstrap compiler) and the prelude compiled
  again in every compilation; a prelude kept in compiled form is a design of its own, and the owner's.
- A unit in a file named `input ...` with a module `SESSION...` given with `--prelude`, or a program in a file named
  `pa68i session`, is taken for a session's input.
- The stage-0 reference interpreter's sum of a NaN and a signalling NaN differs from the compiled engines'.
- The checks of a module compiled for itself (M3) are those of its compilation in its own code, and the program's in
  the runtime's helpers it calls (`pa_native_checks`) and in a routine of it that the optimiser puts into the program;
  the stage-1 `pa68i --native`'s own helpers take the checks of the session's code whose nodes they share.
- A session's input that ends in a module found for it, before its own module began, is thrown away with that module:
  a routine that module stored into a variable of a given prelude before its elaboration was cut still runs away in
  the interpreting session when a later input calls it.
- `posix_exit (n)` in an input: the interpreting session drops the input silently, the compiled one ends the whole
  session with status n.
- The stage-0 interpreting session runs past 24 GiB on an input with a display of 30 000 elements.
- A session under `--supper` reads its inputs in upper stropping, as it compiles them (`int x := 3` is the identifier
  `intx`): only the program unit, a FILE, takes the switch.
- The first-stage reference interpreter keeps what it allocates (a quarter of a kilobyte a call of an interpreted
  routine; a loop of operators and subscripts nothing), so the tests with long rows are sized for it (an installation
  ships the stage-1 one, which collects: D108).
- The stage-0 mode pass holds about 4 MB a level of a mode nested deep (a name of a name ... of an integer 200 deep:
  0.96 GB for `pa68modes`).
- A build for x86-64-v3 or the baseline made here links the C toolchain's static helpers at x86-64-v3 (Ubuntu 26.04's
  `libgcc.a` and `libc`): such a build is made on a system of its level (the README, `doc/native.md`).

### Foreign interface (`spec/foreign_interface.md` section 12)

- Next, in this order: the reference interpreter's reads get the bracket of a blocking call (the compiled runtime's
  reads of a pipe and the session's prompt have it); a jump out of a parallel clause waits for the functions of the
  constituents it leaves also where nothing was lent; callbacks; then the chapter as a revision candidate.
- Open: through C a value with padding is copied by the runtime, a call an argument; a value with several runs of
  padding costs 1 to 3 ns an element; an assignation to a C object looks at every run of its padding; the reference
  engine writes a C object back at a call only; a row copied for a `BLOCKING` call is lost where a jump leaves the
  constituent inside the call.
- A hole onto C as the body of a routine text is an object read at every call (section 12: `PROC f = (INT x) INT: NEST
  C "labs"` reads the bytes of `labs`): through C such an object that is a function does not link (`R_X86_64_PC32`),
  on the other engines it reads the function's code.

### Library (the Standard Library Corpus, decided 2026-11-10)

- Next: comparing texts without regard to case and the mappings that depend on a language, the searches for rows of
  other modes, sorting rows of other modes than `REAL` and `INT` and searching sorted rows, POSIX patterns, encodings
  beyond UTF-8; every operator and standard function for the double-double types of the math modules.
- The assignation of a row costs 75 ns whatever its length; a row of 128 MB costs 0.11 s to get from the system before
  a character is put into it.

### Checks, tools, documents

- Only the README's and `doc/options.md`'s command lines are run by the checks.
- `tests/tools/repl-check.py` given one `.in` file, and `golden-check.py` given one `.a68` file, where each wants a
  directory, run nothing and end with 0 (X201's defects script met the second: its golden judged nothing).
- The IR listing (`--ir-listing`, D109) is not offered by a session (`pa68i`), which compiles every input with the
  whole session again.
- The skill (`skills/pa68`): what it shows is held to the engines by `make check-skill`, what it says in prose is not;
  it reaches a program's command line through the GNU compatibility prelude.
- The editor package (`language-algol-68`): a first load in Pulsar or Atom. ALGOL 68 on GitHub comes with
  github-linguist/linguist#8326 (another grammar); our heuristic for the shared extension `.a68` is offered there.

## How a change lands

A change is built on a worktree of main, verified there (style, goldens, corpora, the A/B against the previous build,
the whole check, both fixpoints, generated programs, its planted defects, an independent review for the larger ones),
landed, and verified again on the repository before it is pushed. A change that lands leaves this document: its
entry goes to the top of `CHANGELOG.md`, a few sentences long; what it leaves open stays here, under its area, in one
to three lines. Measurements belong in `doc/` and in the commit message, the history in the change log.
