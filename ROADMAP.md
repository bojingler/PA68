# PA/68 roadmap

*ALGOL 68 is dead. And we have killed it, with our compilers that were never finished.*

What comes next, and by what the releases are reached (last update 2026-11-27). What has landed is in
`CHANGELOG.md`. The normative basis is the Foundation Specification in `spec/`; the implementation documents are
in `doc/`; the Makefile targets named below are the checks that gate every commit (`doc/validation.md`).

## Where the project stands

PA/68 is self-hosting: stage 0 is compiled by GNU Algol 68, stage 1 by stage 0, and stage 1
reproduces itself through both compiled paths (`make stage1 check-fixpoint`,
`make stage1-c check-fixpoint-c`). Four engines run one typed IR and agree on every test program
and corpus, and with Algol 68 Genie and GNU Algol 68 on generated programs; the 190 programs of the MC ALGOL 68
Test Set are checked against a table of outcomes (`tests/mcts/expect.txt`). The default toolchain
needs no library beyond libc. Bootstrap timings (`doc/validation.md`): stage 0 in 37 s, stage 1 natively in 14 s,
each fixpoint in about 2 min, the whole check in about 9 min (its two halves side by side, 8 and 9 min in a
validation of 10 min, 2026-11-23);
the compiler compiles itself in 10 s at one worker and 6.5 s at 16.

The milestones reached and every slice that has landed are in `CHANGELOG.md`.

## Releases and version numbers

The project has reached Alpha, `0.1.0` (2026-11-27), and released `0.2.0` (2026-11-28) and `0.3.0` (2026-11-29).
From here to a first release it passes two more stages, each
with the conditions that close it (decided 2026-11-11):

| Stage | Means | Reached when |
|---|---|---|
| Alpha, `0.1.0` (reached 2026-11-27) | the first numbered state: what the tools accept is sound as far as we know, and a build can be named | the soundness corrections under way have landed (the purity and capture rules on modules and on the bounds of modes, futures that outlive their environ); `make nightly` is the standing gate; the tools install into a prefix (`make install`) and answer `--version` |
| Beta 1, `1.0.0-beta.1` | the language is closed and sound: a program that is accepted keeps its meaning from here on | every construct of the Foundation Specification is implemented or excluded by name in a conformance statement; the foreign interface (`NEST C`) and modules with visibility through `ACCESS` alone and interface files are there; the third generator `VEC` is there, with its layer for the libraries of graphics processors (equal to `HEAP` where none is attached) and vector instructions for arithmetic on rows; no soundness defect of the deterministic extensions is known, and an independent review of the front end's rules has confirmed it; the diagnostic codes are frozen; the nightly matrix has been clean for fourteen nights in a row with no disagreement between the engines |
| Beta 2, `1.0.0-beta.2` | the toolchain stands on its own: someone outside the project installs it, writes programs and reports against a version | the first complete cut of the standard library, with a mathematical library of our own and the double-double operators; the bootstrap needs a C compiler only (a snapshot of stage 1 as C text), no longer GNU Algol 68; one driver with stable options and the users' documentation; the repository is public, with a changelog and the issues open; a published performance baseline gates regressions |
| `1.0.0` | the promise of stability | release candidates without a finding; a second target passes the matrix |

Version numbers follow semantic versioning. Below `1.0.0` the second number rises with everything that
changes what a program means or what the tools accept, the third with corrections. The number is written
once, in `src/sysio/sysio.a68` (`pa68_version`; `make version` prints it), and every tool and wrapper
answers `--version` with its name, that number and the release of the Foundation Specification it
implements, which is a number of its own (`make check-version`). A number that ends in `-dev` is the state
of development towards that release (none now: main carries `0.3.0`; the first change behind it that changes what
the tools accept makes it `0.4.0-dev`): such a build is identified by its commit. A release
is made only from a commit that has passed the whole matrix, and is tagged `vX.Y.Z` on the commit that carries
its number. Alpha 0.1.0 is tagged `v0.1.0` (1183acb), and its release on GitHub is prepared as a draft (the
owner's request of 2026-11-27, which lifts the rule that nothing is tagged before the repository is public): the
notes and a package of `make install` for x86-64 GNU/Linux, built from the tag in a fresh build that passed the
whole check. Releases 0.2.0 and 0.3.0 are tagged `v0.2.0` and `v0.3.0` on the commits that carry their numbers and
prepared the same way.
Publishing them is the owner's step. The repository has been public since 2026-11-28 (`CONTRIBUTING.md` says how
to take part; `main` takes changes through pull requests).

## Next

- Release 0.3.0 is made (2026-11-29; `CHANGELOG.md` has its changes): separate compilation with interface files
  (M3a to M3c: `pa68c --module`, `pa68nc -c` and `pa68cc -c`, the interfaces, the wrappers' links; D98 to D100), the
  Report profile (X155), POINT stropping (X163), `VEC` as `HEAP` (X156), and the corrections of the two days behind
  `0.2.0`: the primary of a call before its parameters (X161), an unknown pragmat told (X162), the codes settled
  (X157), futures nothing can reach dropped (X158), the pool's leftovers (X159, X160), the Report's operators that were
  missing (X166), sizes beyond the platform's refused and `--fold-sizes` (X168, D102, D103), D80 at the calls of
  modules and behind a jump (X167, X169), inputs of comments alone in a session (X164), the library module named for
  an undeclared identifier (X165). Next is 0.4.0: the runtime's vector kernels, packed loops in the native emitter,
  the layer with simulated devices (the item below). The pages that `establish` is given wait for the owner's reading
  (`spec/manifest.md` names them until then). Towards Beta 1 the conditions are the table's.
- Before Beta 1 (the owner's requests and answers of 2026-11-27, D87 to D90): a third generator, `VEC`, beside `LOC` and
  `HEAP`, for the seamless use of the libraries of graphics processors, and vector instructions for arithmetic on
  rows. Decided:
  - `VEC` yields a name with the scope of a heap name and means what `HEAP` means; only the plain parts of what it
    generates (values that hold no name, row descriptor or routine) may lie in memory a device reaches. Without a
    library attached (`pa68c --vec`, `PA68_VEC` at run time; CUDA and OpenCL first) it is `HEAP` and nothing is
    loaded. `VEC` becomes a reserved word of the extended profile, beside a Report profile for every tool (`--report`),
    so that programs that name a mode `VEC` are read in that profile.
  - Seamless means that a program's values (bit for bit), failures and output never depend on what is attached: a
    device computes only what it computes exactly as the engines do (the rest is done on the processor), orders are
    the language's and the library's, a capability is used only after it is verified. A failure of the language in an
    element a device computes is the program's, as on the processor; a library, a device or a driver that fails is the
    layer's, and the computation is done on the processor (`PA68_VEC_VERBOSE=1` says so). The one exception: a device
    lost while it held the only copy of values in shared memory ends the program with `F-resource-exhaustion`.
  - `VEC` storage lies in memory the device and the program share where a device verifies it, with a scheduler of
    shared memory (one device, then several: prefetch, eviction, computations cut to what fits, copies of values that
    are only read). Where a block lies is the scheduler's decision at run time, from the device facts measured at
    attach (a tool `pa68devices`, kept per device and driver) and from what the compiler hands it of each `VEC`
    generator; never from a size fixed by the compiler. The memory a program may take of a device is a switch
    (`--vec-memory`, by default the free memory at attach less a tenth or 1 GiB, the larger). A site's history is kept
    for the run only.
  - What runs on a device: the library's operations on whole rows and the bodies of pure `DPAR FOR` loops, where a row
    lies in `VEC` storage and the measured costs say it pays; device texts are PTX and OpenCL C written at run time, so
    an executable carries no vendor's binary. `LONG REAL` stays on the processor before Beta 1; the reference
    interpreter never uses a device.
  - Vector instructions on the processor come first: kernels of the runtime chosen by the processor's features at run
    time, packed loops in the native emitter, both giving the bits of the scalar code (reductions over the library's
    trees).
  - Co-execution: the scheduler divides one computation between the devices and the processor's idle workers in the
    shares that make them finish together (a closed form over measured facts, corrected by the run's history);
    element-wise work is divided anywhere, reductions, scans and sorts at nodes of the library's trees (the bits are
    the whole computation's), a failure is the least index of all parts, ranges are cut at the memory's migration
    unit, and the whole goes to one side where the division would not pay its own cost. One device and the processor
    with the scheduler in 0.5.0, several devices in 0.6.0.
  - The collector takes care of `VEC` storage (the concept's 4.10): its blocks are the collector's, in arenas of a
    second kind, one set per domain, marked and swept with the heap; a collection is due at a domain's own allowance
    (D44's rule per domain, bounded by what the devices' budgets leave), when the scheduler finds a device full (a
    collection before it evicts) and when a domain opens its reserve; a block a running kernel uses is not freed; the
    collector's modes (stress, poison, verbose) work per domain. A program compiled through C keeps its `VEC` storage
    on the heap and gives devices copies made for each computation.
  - The changes and their releases: 0.3.0 (with separate compilation): the Report profile's switch; `VEC` as `HEAP` in
    the front end and every engine, with its allocation sites numbered (both built: X155, X156; `spec/vec.md`). 0.4.0: the runtime's vector kernels; packed
    loops in the native emitter; the layer with simulated devices, `pa68devices` and `--vec-memory`. 0.5.0: the OpenCL
    and the CUDA backends, the scheduler for one device. 0.6.0: the device emitters, the precision of every mode on
    devices, several devices and their scheduler; then Beta 1. After 1.0.0: HIP, Level Zero, Metal. Ports to Windows
    (where configurations with several devices are to be tested) and to macOS are earmarks, prepared in the concept
    and not scheduled.
- What the Report profile leaves (X155, `spec/manifest.md` section 5): `--report` gives the program its profile and
  nothing else; a unit's own profile (the pragmat `PR profile ... PR`, and with interface files the profile they
  record, Foundation §0.3), a session in the Report profile (`pa68i --report` reads a FILE only), the module facility
  in the Report profile (`spec/modules.md` §1 allows it, `--report` disables it) and the imports across profiles
  (`E-LEX-1`, `E-MOD-5`). With separate compilation (M3) an interface records its profile (`options profile=extended`)
  and a packet is compiled for linking in the extended profile only (`--module --report` is refused): every module is
  extended, a program of the Report profile accesses none, so no unit imports across profiles yet; the codes stay
  unissued until a unit's own profile (the pragmat) exists.
- What the check of the Report's operators holds as known (X166, `make check-operators`): `L next random` (RR
  10.2.3.12.k) at the lengths other than the plain one; the plain generator (10.5.1) is there. A real at FP4 or FP8
  below 1 that is "uniformly distributed" needs a design first (FP4 holds 0 and 0.5 there).
- What `--fold-sizes` (X168, decision D103) leaves: it folds declarers and denotations; the identifiers of the
  standard environment written with more sizes (`long long long max int`, `long long long sqrt`, which Algol 68 Genie
  declares) are tags and stay undeclared. A port whose target records other sizes gets them through `Target`; the
  front end reads the host target's today (one target).
- What the conformance statement found (X152, `spec/conformance.md` section 13), none of it repaired there: one
  program run for every row, where it disagreed with a document the row says what the run does. The four
  disagreements of the manifest with the engines are decided (D94 to D97) and settled (X161, X162, X163, X157).
  A malformed UTF-8 sequence in a source is refused, but the tools of the bootstrap stage decode it with the bytes
  behind it (the text beyond ASCII is decoded by the bootstrap compiler's library, X98), so the message may be about
  a string or a comment that is not closed (`# \xff #`), not about the sequence.
  Not checked though Companion M names codes for them: a label or a completer in a module's prelude, a declaration
  in its postlude (`E-MOD-6`), a particular program given with `--prelude` beside the program (`E-MOD-11`: taken
  and not elaborated).
- The module facility after Companion M, Draft 3 (work package M2; `spec/modules.md` section 10 has the list). What M2c-2 and M2e left: an access clause that invokes in the text of a constituent of a parallel clause (`E-MOD-14`, at any depth), or directly in a format text or a bound (with a routine text, a loop or a label between it runs since M2e); a mode of a module on the stack whose bound is a routine of its own, applied in the text of another module on the stack (the routine would be one of what that module takes from its invoker: `E-MOD-14`; in the clause that invokes the module it is handed there since M2e); a routine text in the text of a module on the stack over what that module takes from its invoker has the scope of that module's invocation, not of the declaring one (in an access clause's enclosed clause it has the declaring invocation's scope and takes what it applies by value since M2e); item 2 for format texts: a format text over what the modules of a clause on the stack declare, kept by a module, is `F-scope` (it has the scope of the place it stands in), where the static form runs it. The generators of module programs (`tests/tools/mod-gen.py`, both kinds) and of lifetimes (`tests/tools/mod-life.py`, the sets of the reviews of M2c-2 and M2d-1) are in the check since V12; what the planted defects of the module slices show they still do not make (`doc/validation.md`): a module and a mode of one word revealed by two modules of one revelation, a jump into a module's prelude that is done (X138), modes whose bounds the modules on the stack hand on, semaphores among constituents that invoke (the strands of postludes), the refusals `E-MOD-14` and `E-IR-7`, sessions, `JIT` and `GA68` accessed. What M2d left: a module declared in a range in a session of the interactive engine or in a module compiled for itself (`E-MOD-15`). Old things the review of M2d-2 met: two packets found by their names that refer to each other without a cycle of heads are `E-MOD-8` (the finder places a packet before every packet that accesses it). A packet that publicizes a module cannot be used in a session (`E-MOD-15`, as every module declared in a range there). What separate compilation (M3, 0.3.0) left: the stack form across objects (a module compiled separately is invoked once, by the particular program's access clause: `E-MOD-14` elsewhere), a module that a module compiled separately publicizes and a carried mode whose bound is a routine of its own (`E-MOD-21`), the library installed as objects, interfaces inside objects, archives and the module map, imposed interfaces, trust records (`spec/modules.md` section 10); two modules whose keys have one number are refused (`E-MOD-20`), not told apart; the positions of a carried text read from the module's object, so that a change that moves a carried text (lines inserted above it) need not change the digest and compile the accessors again; the setting of `--fold-sizes` in the interface (it records the profile and gnu only: a packet compiled with the switch is refused, `E-SYN-54` at its carried text, where an accessor is compiled without it, and not told as an interface of another setting). Met by V12's generator (diagnostics only): a mode declared directly in the enclosed clause of an access clause that reveals a module of that word hides the module for the nodes (`E-MOD-19`) and not for the tokens, so an operator and its priority that the hidden module publicizes are still read there (its formula gives `E-MODE-127` where a mode declared in a range around gives the syntax errors of `tests/mod/fail_hidden_mode.a68`).
- What X165 leaves (the hint of an identifier or a mode indication that a module of the library publicizes;
  `doc/libraries.md`, "How a module is found"): an operator that no declaration applies to where a module publicizes
  one for its operands (`E-MODE-127`; `ROWS` publicizes operators alone, and it gets no hint); the generator of the
  index reads `.a68` files only (a module in Markdown form is not indexed); a directory without an index gives no
  hint; a file of a module's name earlier on the path that holds something else takes the hint away, though the
  finder passes over it; with the interface files of separate compilation a module may be found as an interface,
  which the test of "found first there" (`module_file_in` in `DRIVER`) does not look for yet.
- From the MC Test Set (2026-11-13; the `known:` marks of `tests/mcts/expect.txt` and what the triage found beside them).
  Every output is judged now. A routine of the outermost range assigned to a heap name fails, by the letter of the
  Report and by decision D63 (`spec/manifest.md` section 7); two programs of the test set expect it to run.
  Modes: values are deflexed all the way since X128, but a formal declarer inside a routine mode or a union is kept
  as it is written, where the Report deflexes it too (RR 4.6.1.b): `PROC (STRING) INT` and `PROC ([] CHAR) INT` are
  two modes in PA/68 (a routine of the one is no value of the other; Algol 68 Genie agrees), and so are
  `UNION ([] STRING, INT)` and `UNION ([] [] CHAR, INT)` (a value of the one unites into the other, names and rows of
  them do not mix; Genie unites and then chooses no alternative). The mode table would build such declarers deflexed.
  One more, met by X133: a mode declaration with a formal declarer (`MODE Bag = STRUCT ([] INT items)`, where RR
  4.2.1.b wants an actual one) is accepted, every variable of the mode then holding an empty row in the field that
  takes no other (`F-bounds` at the first assignation). (The other, a union written with one constituent, is
  `E-MODE-103` since X144.)
  Two things the review of X128 met: a chain of two hundred structure modes, each holding a name of the next, costs
  the native compilation 11 GB (5.7 before X128, which doubled it; four hundred take more than 24 GB on both,
  `build/validation/x128/review/work/cost/z_chain200.a68`); and, older, two operators of one range on
  `UNION (INT, BOOL)` and `UNION (INT, CHAR)` are accepted (Algol 68 Genie too), though RR 7.1.1.k, l makes them
  firmly related (`build/validation/x128/review/work/p/o07_unions_related.a68`).
  Transput: the
  size given to `establish` bounds lines and characters, not pages. `L next random` of the other sizes are holes of
  the engines.
  The two programs that read more than a number are given no input and count as checked while every engine ends them alike (D67).
- What transput costs (measured with X59 to X63, `doc/transput.md` "What a conversion costs", "What a value
  written costs"). A call of `print` or `printf` leaves the row of its values (64 bytes a value, 144 where a
  format may stand among them: the compiler makes a row display on the heap also where the routine called does
  not keep it); measured on a million `print ((i, new_line))` (2026-11-21), that row is no cost one can see: the
  same values written by two calls or through `put` of a `whole` take the same time, and the collections take 2 ms
  of the 640. The formatless output looks the record of a file up twice for `print ((i, new_line))` since X122
  (it did ten times, a fifth of the time), the formatless input once for a read of an integer since X125 (it did
  five to eight times), the formatted transput once a call and once a value since X126. A value
  under a picture took 2.7 µs natively, two fifths of it in reading the text of the picture
  again for every value: since X127 a picture without a routine is staticized once for the
  text of its format
  (a value written under a picture 12 to 36 % faster natively, one read 9 to 18 %; one under a picture with a routine 4 to 9 % slower, which X130 reads twice). A value
  read under a picture is put together in a row since X131 (a tenth less storage, no time that can be told),
  and a line that a stream fetches is made twice (the bytes are the reader's window since X151, not the file): a
  hole that reads into the row of the line would leave nothing of the 426 bytes the fetch leaves, for some 3 % of
  a line read natively (X151 measured and left it, `doc/transput.md`, "When a file is read"). The limb loops of the runtime core take three nanoseconds a
  limb as the C backend compiles them, which is what the 2 ms of a `LONG REAL` near 1e4900 are made of.
- What X151 leaves (`doc/transput.md`, "When a file is read"). The reference interpreter's reads of a pipe, a named
  pipe or a terminal are plain calls of its host: a constituent of a parallel clause that reads such a file holds the
  others, as its read of the standard input does (the compiled engines make the read a wait); at the first stage it
  reads a byte a system call and decodes bytes that are no UTF-8 as GNU Algol 68's library does. What a C function or
  another process writes into a file after the compiled engines' reader has read its block is seen at the next block.
  `errno` after a call that succeeds is not GNU Algol 68's (its executables leave what the C library last failed
  with).
- What the formats series left (X130 to X132; its review, 2026-11-22). A routine text inside the unit of a format
  is made over the frame of the unit's routine whatever it needs (`home_of_text` in the lowering stops at a format
  unit): a replicator that writes under a format of its own (`n (printf ($ n (w) d $); 1)`, `w` of the program)
  faulted on the compiled engines and is F-scope since X132, where the routine needs only the program. A format
  pattern written as a format text over a routine's value (`$ f ($ n (k) d $) l $`) is F-scope ("a yield is newer
  than the environ it leaves") on every build; through an identifier it works. A picture that a flush takes
  ahead is staticized there, its routines called at the end of the call, where the Report calls them with the
  next value; a routine of it over an environ that has ended fails there. A value under a choice picture whose
  literals have routines costs a third more natively (half again through C) since only the chosen literal is
  staticized: a state of the picture's own (the text and the routines as they were) is made for every value, where
  one an association would do. Of a choice picture the own insertion is
  staticized with the picture, before the value, where the Report staticizes it behind the chosen literal. The
  insertion behind the picture of a format pattern is staticized when the pattern is taken (the Report's text is
  not consistent there). Through C, where a jump arrives at a label of a routine, the frames below the routine's own
  frame leave the registry of watched frames (X123 gave the C function's frame address, below which that frame lies,
  and refused an event routine or a format over it behind the jump); a frame of a routine the C compiler put in place
  in that function, lying above the routine's own, stays registered until the function returns, so a routine over
  it, left by the jump, is taken for alive meanwhile.
- What X42 and M2e leave. A mode whose bound declares, loops, generates locally or holds a routine text, declared
  outside an `ASYNC` body or a pure routine text and applied inside it, is refused (`E-EFF-4`): the body elaborates
  the bounds of such a mode over what it has captured, and the bound is a routine over the environ of the
  declaration, which may have ended (a unit of a `DPAR` and the body of a `DPAR FOR` call it over their creator's
  frame since M2e, the creator waiting for them). It would need a copy of that routine inside the body. Inside such
  a bound walked for a body, a bound that is a routine of its own again is refused too (the walk is one deep).
  Older, met by the second look of M2e's review: a unit of a `DPAR` that is a routine text, rowed where rows of pure
  routines are wanted (`[] [] PURE PROC INT rs = DPAR (INT: m + 1, INT: 2)`), is refused (`E-MODE-110`): the rowing
  does not make the text pure, as a strong position of the mode itself does.
- The prelude's tables of files and of their views never shrink: every open makes a record and a view, every
  routine that sets an event routine or a terminator a view (X124: whether another `FILE` holds a view cannot be
  told, since a `FILE` is an index the collector does not follow). A `FILE` that the engines represent as a name of
  its view would let the collector free both.
- Also from that review: the collector's stress mode on the native engine takes minutes for a program of tasks
  that the C path runs in 0.04 s (52 s, 83 s and 232 s at 1, 2 and 4 workers for one generated program).
- The optimiser's deferred items, each with its measurements: escape analysis, chunking and SIMD
  under the floating-point policy, atomic elision.
- What a parallel map and sum cost (a round over eight million reals with a body of two operations, natively
  with the optimiser, measured 2026-11-18 behind X87 and X85; the plain loop into a row takes 29 ms, 3.7 ns an
  element, the loop that sums 21 ms, 2.6 ns). At one worker a `DPAR FOR` with the body in place takes 2.6 ns an
  element, and since X84 so do one that calls a routine named outside (2.4 ns in a table where the body in
  place takes 2.5; 4.6 before: the routine is a value the body holds, and the optimiser knows it now where
  the body is made and puts it in place) and `map_real` of the library with a routine that is known at the call
  (2.5 ns; 4.7 before: the call gets a copy of `map_real` for that routine); `sum_real` 2.0 ns, a reduction
  with a simple routine that is known at the call 2.7 ns since X90 (5.3: the reductions' routines are copied for
  it with the routine in place). At 16 workers a round of the loop in place takes 2.2 ms, with a routine named outside
  2.1 ms (3.3 before), `map_real` 2.0 ms (3.3), `sum_real` 1.5 ms (`doc/native.md` and `doc/libraries.md` have
  the tables). What is left:
  - the call of the routine for every pair of a reduction and for every element of a map where the routine is
    not known at the call or is not put in place (a routine variable, a routine with a frozen environment, one
    longer than the inliner copies, a routine with a row or a variable of its own in a reduction, a fifth
    routine for the reductions' loop: the item on X84 and X90 below);
  - the task size of a reduction with a routine is a fixed number (1024 elements: the library does not know what
    the routine costs; the runtime measures the first turns of a `DPAR FOR` and cuts the rest by what they cost,
    a reduction does not);
  - `prefix_sums` of a million reals takes 34.4 ns an element at one worker and 18.1 at 16 since X89 (165 and
    73.5 before: its serial part works in one row), a scan with a routine 35.7 and 12.9, `sort_real` 169 and
    31.0 (291 and 56.2). What is left there: a scan needs a call or an addition for every element of every
    right half of its tree, ten an element for a million, 2.4 ns each in the library's loop, and ten to twelve
    nanoseconds for every node of two to four elements (larger nodes written out, as the reductions have them,
    would make the block's frame larger still); a step of a merge takes five to eight nanoseconds; every level
    of tasks above 1024 elements makes a row and copies one, and the top merges of a sort are serial (a merge
    by tasks would make other comparisons: the same row for numbers, another for a row with values that are no
    numbers, which the tree defines now); the number from which tasks are made is one for all three and right
    for none everywhere (`doc/libraries.md` has what was measured on both of its sides: the item above, for a
    scan and a sort); a routine that a scan is given stands in place where the call knows it and it is a
    simple one (X90: in a table of the two 30.1 ns an element for a million where a call of it takes 56.4),
    four such routines in one compilation, and is a call for every element of every right half otherwise (the
    item on X84 and X90 below); a routine that scans a row of five or more elements with itself takes 4070
    bytes of stack a level natively, the block's frame, where a call at the top of the tree took 2144 (a call
    at the bottom of a hundred elements 8876): a block with a smaller frame would mend it (and a routine that
    scans a row of two elements with itself goes 1794 bytes a level natively with the optimiser where the
    library before X89 goes 1763 since X90: the public routines put in place bring their values into the
    caller's frame); such a routine also holds two rows of the data stack a level where it held one, the row
    it scans and the row of the block's prefixes, which were rows of the heap, and goes half as deep where the
    data stack of 1 GiB is the limit (rows of a hundred elements or more under a machine stack of gigabytes; a
    program that ended there fails now): a routine that could yield a row it made on the heap without a copy
    of it (16 bytes an element a call today for 8) would let the prefixes stand there for nothing; and for a
    row that is a value, which was never copied for the call, a sort of one element takes 15 ns for 8.5
    through C with the optimiser (the row is made anew: a routine that yields the row it is given cannot be
    lent a variable) and a sort of two 72 for 67 (a sort of two to four elements goes through the block; with
    the two written out in a routine of their own, as a scan of so few has it, 36);
  - a `DPAR` costs about a microsecond at one worker and more among many (which is why a sum makes no task of
    fewer than eight thousand elements), and a `DPAR FOR` over one element 250 to 280 ns whatever its body;
  - the loop of a reduction clears a frame of 3000 bytes and makes two small rows at every call, sixty
    nanoseconds, which is why a tree of at most sixteen elements is still the recursion; a routine with a
    smaller frame would let the loop begin sooner (through C it is the faster from about ten elements on
    already, and through C with the optimiser rows of 12 and 16 elements take 1.05 to 1.10 of the time before
    X85); a routine that reduces a row of 17 to 32 elements with itself takes a fifth more stack a level
    natively than before X85;
  - a row is still copied at a call where the routine is not known (a routine variable or parameter), is not
    pure, or where another actual parameter is elaborated (`total (a, 1, UPB a)`: only identifiers and
    denotations count as quiet);
  - a C function of the program's own (`NEST C`) may leave the upper halves of the vector registers in use as the
    runtime did before X87 (`doc/native.md`), and the native text behind the call then waits until a function
    of the runtime clears them (not measured): the emitter could clear them behind a foreign call where the
    processor is known to have the wide registers, or write real arithmetic in the VEX forms, which keep no
    upper half.
- A routine known where a deterministic body or a routine takes it (X84, X90), what is left a call of the value:
  a routine with a frozen environment (a pure text over values of the routine it stands in; the compiler's own
  five maps call such routines), a routine variable, the body of a future, a routine longer than the inliner
  copies in place. Not copied: a routine with a routine text, a frozen pure text, a future, a parallel clause or
  a jump out of its own (a copy lies elsewhere on the static chain, and their instructions name a frame by its
  depth or a routine that is no body). The copies of one routine add no more than the growth bound of the copies
  in place (a thousand instructions: 29 copies of `map_real`), or four copies where the routine weighs no more
  than that (the loop of the library's reductions weighs 481: four routines for reals and four for integers in
  one compilation, a fifth is a call in the loop); which calls get a copy beyond that is decided by the order
  of the text, not by what the calls cost (`--explain-opt` names them). The library could make the bound
  matter less by keeping what takes the routine small (the loop of a reduction writes out 56 calls of the
  routine; a copy of it for a routine of forty instructions is 2700 instructions, which the weight does not
  count: what is put in place inside a copy is judged as in any routine). Places for values and slots are not
  shared between the texts put in place in one routine, and a slot or a value that may hold a pointer is
  cleared at every call wherever it stands. So a copy for a parameter that is called or given on is made for
  a simple routine only (no range, no name of its own), and outside a loop only a light routine stands in
  place in it (no slot, values of plain modes): the larger of two is called at the seven calls of the tree of a
  short row and stands in place in the loop of a long one; a routine with a row of its own gets no copy and a
  reduction with it takes what it took (21 ns an element). In a loop of such a copy, and in a copy of the
  other kind at any call, the routine stands in place whatever it is, as a routine named there would: what it
  needs cleared is cleared at every call of the copy, also where the loop runs no turn (a routine of six
  `whole` calls: 7.3 ns a call for 3.7; the same from one turn on). An emitter that gave the texts put in place at
  different calls the same places would lift both limits. A routine put in place outside a copy still gets
  slots for its parameters, which stay in the frame when their stores are forwarded (in copies they are the
  arguments' values since X90): the frames of routines with many short routines in place are larger than they
  need be, the compiler's own among them. In the native text a closure of primal scope whose static link is a
  frame further up no longer makes its maker take an environ of its own (the call of a copy is one); a closure
  with the scope of a frame further up still does, though it reads that frame's age and not its maker's
  (nothing was measured that needs it). The text through C takes an age at every call of every routine.
  A body still takes the routine as an argument it never
  reads. The body of a `DPAR FOR` counts as a loop for the copies in place, the units of a `DPAR` do not. Under
  the optimiser a routine handed to such a routine before its own declaration has been elaborated runs, where
  every engine says `F-undefined-value` without it (undefined by the Report; the engines differ on early
  calls already, `doc/validation.md`).
- Where a program's frame lies in its page (met by the review of X89; a cost of no code). The static frame of
  a program stands behind the frames of the modules it accesses, and the local rows of plain elements have
  them at the far end of the data stack, which ends on a page. Where the slots that a loop keeps writing come
  to have the low twelve bits of the elements it reads and writes, a short loop takes 4 to 9 % more: a plain
  loop of running sums over four elements 23.9 ns a round, 26.3 with the program's frame 224 bytes further on
  (the bytes by which the frame of `PARALLEL` grew with X89, which is how it was met), 24.0 with it 32 bytes
  further still and 25.9 again a page on; moving the loop's code by 16 to 48 bytes changes nothing. The
  reading, an inference without a counter: the processor takes a load from the one for dependent on a store to
  the other. Any change in the size of a module before the program moves the frame, so a table of short loops
  differs by that much between two builds for no reason of their code. To try: the far end of a data stack a
  part of a page away from its end, or the frames of the units apart from what a loop writes. A second case is
  open: a plain loop put in place in a routine whose frame grew from 5952 to 8224 bytes takes 4 to 9 % more
  for rows of 1 to 17 elements natively with the optimiser, the same instructions, wherever the routine, the
  stack and the static frame lie; which property of the frame's layout does it was not found.
- Declarations that are never needed at once (what X129 left). Since X129 the values of a routine share places in
  its frame (`doc/native.md`, "One place for what is never needed at once"): the stage-1 interpreter's frames are
  1.06 MB in all where they were 2.33, the compiler's 0.97 where they were 2.62. What they still hold is mostly
  declaration slots, one place each: `run_program` (19 040 bytes: the 180 routines that fill `hole_op`), `lower`
  (14 288), the native emitter's outer routine (18 992), `generate_c` (15 376). Two slots could share a place where
  their ranges exclude each other (the `enter`/`leave` brackets of their serial clauses) and nothing can reach the
  slot of an ended range: the routines inside that read it by the static chain (a routine value made there may
  outlive the range only within its scope), a frozen environment (it copies the values), the later inputs of a
  session (the program's and the modules' slots, X39), a jump back into the range. Beside it: a value that lives in
  a register (a home, X8) still has a place in the frame, shared like any other but never written.
- Zeros by `xor` in the native text (the xorz study, 2026-11-28). The native emitter writes `movl $0` and `movq $0`
  for zeros; `xorl %r, %r` (and `pxor` for a vector register) makes the text 0.8 to 1.5 % smaller and no time moves
  beyond the spread on this machine (Zen 5; the compiler compiling itself 0.4 %, while placement alone moves a small
  program by up to a fifth). The forms go into the next emitter slice that touches those handlers, with a check over
  the native text that no zeroing `xor` stands between a flag writer and its reader (the one such place today: the
  `movl $0, %ecx` before a `cmovl` in the row words). The C compiler at `-O1` writes no `xor` for a zero either.
- The frames of the interpreter that PA/68 builds, behind `hole` (X101; `doc/native.md`, "What a frame costs"). What
  a run's prologues clear names the next: `hole` itself still has 5856 bytes behind X105 (7920 behind X101: the
  checks behind an alternative with their messages, the path of the 128-bit sizes) and was 7 to 16 % of what a run
  clears, about a fiftieth of its time; `step` (1424 bytes, entered for every instruction), `op_ld` (1008),
  `op_const` (5680), `resolve` (752), `fit_as` (2960), `copy_value` (2576), `assign_to` (10 800), `op_ret`,
  `call_value`, `push_act` and `op_call` (1168 to 1312) are the rest:
  their clearing made twice costs an interpreted program 1 to 22 % (the program of calls
  most; two texts that differ so also differ by up to a tenth by where their code lies). They are no clauses over
  alternatives, so their remedy was X129 (places shared), or routines for their rare branches (the failures of
  `assign_to`). Since X129 the values of these routines share places: `op_ld` 832 bytes, `op_const` 2384, `resolve`
  592, `fit_as` 1712, `copy_value` 1248, `assign_to` 3072, `op_ret` 864, `call_value` 912, `push_act` 768,
  `op_call` 880, `op_hole` 848, `hole` 2048, `hole_wide` 6784 (23 760 before); what all prologues of a run clear
  went from 26 to 55 GB to 14 to 35 GB, and the loop of integer operators takes 1.42 s at stage 1 for 1.56 beside it,
  the program of calls 2.43 s for 2.61 (the build before measured in the same table; X129's table in
  `doc/native.md`). In the compiler `derive` has 3552 bytes (35 040), `emit_hole` 9952 (101 280), `raw_hole` 5072
  (59 136), `generate_c` 15 376 (89 392), the native emitter's outer routine 18 992 (80 672): what a compilation of
  the compiler's own sources clears went from 134.7 to 58.4 GB.
  The interpreter that PA/68 builds is still the slower one by far: the loop of integer operators
  takes 1.72 s under it and 0.42 s under the interpreter of the bootstrap stage, the program of calls 2.65 s and
  0.91 s (X105, which made a value of the interpreter 32 bytes where it was 144). A profile of the loop of integer
  operators at stage 1 behind X105 (470 samples by gdb): `hole` 14 %, `step` 12 %, `fit_as` 6 %, `op_ld` 6 %,
  `pa_scope_d` 4 %, `op_hole` 4 %, `set_reg` 4 %; half of the samples of `step` and a third of those of `hole` lay
  in their prologues, whose frames held the places of what they do rarely: X106 made those routines of their own,
  and `step` stands in place in the routines that run a task now (integers 1.50 s at stage 1). Next: what every
  handler copies (the instruction, `fit_as` behind every result, `hole`'s own 4800 bytes); the scope of a value
  asked at every assignation is read in place since X112 (integers 1.41 s). In the compiler: `derive` of the coercer (35 040 bytes; 88 000 entries for a program of one line, 1.4
  million for the compiler on its own sources) is 26 to 36 % of what a compilation's prologues clear, and by the
  interpreter's figure for a byte cleared one to three hundredths of its time; `emit_hole` of the native emitter
  (101 KB; 289 entries for a program of one line, 15 000 for the compiler's own sources) and `raw_hole` of the C
  emitter (58 KB; 3400 entries a compilation through C) are clauses over the groups of holes as `hole` was, at most
  two hundredths of what a compilation clears; `generate_c` (87 KB) and the native emitter's outer routine (78 KB)
  are entered once. Met beside it: eleven alternatives of the interpreter's `hole` are names of the catalogue that
  no unit of the standard environment has as a routine's body (`print`, `put`, `newline`, `newpage`, `space`,
  `backspace`, `read`, `stop`, `stand in`, `random`, `compl parts`), so no program reaches them; and of the layer of
  GNU names `string_to_int` and `string_to_real` are holes of the reference interpreter alone (the compiled engines
  say that the hole is not implemented), `gets` and `getchar` are a failure of the implementation on every engine
  (the standard input is not implemented there, each engine says with its own name), and `perror`, which every
  engine writes alike, has no test.
- What a prologue clears (X95), what is left. (1) The stores written out make the compiler's text 4.4 % longer.
  Worked out from its own native text (with runs written out up to eight): clearing a gap of up to four cells
  between two runs as well would bring its clearing code from 459 KB to 110 KB for 11 % more stores executed;
  measured since with gaps of 8 and 16 cells, that is the slowest of the candidates on frames with a value that
  may point every few words (they are cleared nearly whole) and no gain elsewhere. A store through a base that moves along the frame
  is five bytes for nine. (2) The known price (`doc/native.md`): a recursion repeated over a stack beyond about
  24 MB through frames of four kilobytes and more is up to 2.7 times as slow as with the string store (3000
  levels of eight kilobytes 1.3 times, 5000 levels 2.65 times; 8000 levels of four kilobytes 1.5 times; with all
  128 workers recursing a tenth of the depth).
  Since X129 the cells a prologue clears are one run (the places that may point lie first in the value area), so
  a frame with four kilobytes and more to clear has the string store: none of the stage-1 tools' routines that
  clear that much is without it (81 of 91 and 98 of 113 were), and the review's recursions through frames of values
  of eight and four kilobytes take 6.5 to 8.2 ns a level at every depth (their frames are 400 bytes now; the build
  before 63 to 394 and 40 to 221): the price is gone where it was met, and comes back only for a run below four
  kilobytes through which a recursion goes beyond the caches (`doc/native.md`, the known price).
  Candidates, none built: in the prologue of a routine with a frame of four
  kilobytes and more a branch on how deep the stack is (the string store beyond some depth, the stores above
  it: the string store loses 29.5 ns to 20.9 at 30 to 100 levels of four kilobytes, so the depth must be
  known, not guessed); a store that fetches no line. (3) Words or vector stores: where the frames of a
  recursion lie in the second-level cache a vector store costs more than two stores of a word, where they lie
  in the first it costs half, and why is not known here (no counters; at one frame size `movdqu` for `movups`
  made the stores as fast as the words, at another nothing did). The rule clears runs of one and two cells by
  words; a routine with names standing apart is therefore as fast as before as a leaf and not a fifth faster.
  (4) A routine's entry is not aligned (the emitter aligns loop heads): a prologue's length moves all code
  behind it, and one of the review's rows was that and nothing else (1.06 to 1.09); `.p2align` there is to be
  measured. (5) A routine with one frame of many kilobytes in hundreds of short runs is what the rule serves
  worst (the stage-1 interpreter's `hole` before X101 took it apart: 142 kilobytes, 109 of them cleared in 492
  runs where main had one string store, and an interpreted call some per cent slower by that routine alone; with
  X101's interpreter the rule is the faster one); the native emitter's `emit_hole` and the C emitter's
  `raw_hole` are such routines still (the item on the frames of the interpreter that PA/68 builds). (6) A value that may point and is left uncleared only keeps a block alive, so the run tests show
  such a cell only under the poisoning builds of the slice with their collector, which are no part of the check; in the check stand `clears-check.py` (the rule read from the text) and
  `tests/run/early_slots.a68` with the optimiser (a bare routine's slots). Planted, the header left uncleared
  passes every run test, with the poison's fill and without: every word of a header is written before it is
  read as the tests go, which nobody has shown word by word (two and a half stores a call would go with the
  proof). (7) With cells a slot of a routine put in place costs half a
  store where it stands and no string store: whether a routine with a slot should stand in place again at the
  calls of the library's short tree (X90's rule `light`) is to be measured.
- Old defects that the review of X95 met, each with its program in `build/validation/x95/review/work/p`: with
  the optimiser an identifier applied before its declaration reads the value of the previous elaboration
  where its routine is put in place in a loop or the declaration stands in a loop body, natively and through
  C, where the reference engine yields the first value (`forward1.a68`, `forward3.a68`: `6 101 3.00 132 8 44`
  for `4 3 2.50 99 5 23`); a structure result of eleven bytes is loaded by two loads of eight
  bytes, the second one byte beyond the frame (harmless: `tests/run/frame_values.a68` with `--opt`).
- Left by X86 (a row that cannot be had is refused where it is made; a row without elements is one whatever its
  bounds): a row that passes the rules and is too large for the data stack or the system's memory is still the
  allocator's refusal, without a position, and it ends the program, also a session and from inside a task. A
  compiled session does not give the data stack back after an input that failed: a routine with a local row of
  200 MB that then fails (by a refusal of X86 or by any other failure, `bounds` for one; the same before X86),
  called by five inputs, leaves the sixth with `the data stack is exhausted`, which ends the session (found by
  the review of X86). Giving the storage back at a failure is unsafe as it stands: an input's outer-level storage
  has the primal scope (X100), and a failed input may have stored the name of one of its variables into a variable
  of a kept input; only what nothing kept can name (the activations of the routines it called) may go. The
  first-stage reference interpreter makes every row it may make cell by cell (a row of
  2^28 elements takes the machine's memory) and lays a number out in whatever width its host's integers hold
  (`whole (5, 2^30)` likewise). A number laid out in the width 0 with so many digits that its text cannot be had
  (`fixed (x, 0, 2^62)`) is refused at a place of the runtime core on the compiled engines: the width is asked at
  the call, the number of digits is not. The size of a display of rows is a product the C text does not test (it
  wraps only for 2^17 units of one row of 2^46 bytes: no program reaches it). The library and the prelude at
  the ends of the integers, for rows WITH elements (rows without elements, whatever their bounds, are done; so
  is whoever walks a row in the runtimes and the emitted texts). The library's routines yield `LWB s - 1` for
  "none" and work out places beside a row's bounds (`UPB s + 1`, `i - LWB t`), which are no integers for a row
  that begins at the least integer or ends at `max int` (X85 took this out of the reductions; the texts, the
  kernels and the encodings still have it). The prelude walks one past the upper bound of a text it writes,
  reads or associates (`pa68_put_string`: `k +:= n` behind the last character; `pa68_take_text`: a loop to
  `UPB s + 1`), so a text with characters that ends at `max int` cannot be written, read or associated: `print`,
  `put` and `printf` with a `g` frame write its characters and then fail with `bounds` on the engines that do
  not check overflow, and fail with `integral overflow` before a character is written on those that do (the
  interactive engine, the reference interpreter); `put` to a file likewise; `associate` with such a text fails
  in either way, with a text that ends at `max int - 1` on the checking engines alone, and so does `readf`
  with three `a` frames into `[max int - 2 : max int] CHAR`. A text that begins at the least integer works.
  It is loud, and no storage is at stake (found by the second look at X86); one slice, with a generator of its
  own for rows and texts with elements at both ends of the integers through the prelude and the library.
  `tests/tools/lengths-check.py` knows two forms, `UPB x - LWB x` and a whole row trimmed: a length or a trim
  worked out another way is found by the tests of such rows only, and the compiler's own sources (17 such
  differences, all of rows the compiler makes from one on) are not read by it. Met on the
  way and left: a format with a replicator of 2^61 frames allocates without an end.
- What X158 leaves of futures nobody awaits: a future that something reaches still takes idle workers before
  younger children when nobody will await it (the order of idle workers, D60: the fifth review's `specfirst`, three
  futures held by the program's variables, 4.1 s against 1.9 at four workers); a frame slot that still holds a
  future the routine no longer uses keeps it until the routine returns. Through C no collection runs, so there the
  futures nothing reaches run as before.
- Earmarked by the owner (2026-11-11): a compactor for the heap, when it comes. The collector does not move
  blocks today (`rt/sys/src/gc.rs`); a compactor works deep in the runtime with the world stopped, and what it
  moves is memory by the megabyte, so it should profit from what X13 found for the long copy (slabs, several
  participants, each bound to a chiplet while the copy runs). Most likely it gets a long copy of its own that
  takes the values measured in (from what length a copy is long, the slab, the number of participants) and does
  not call `pa_x_mem_copy`: that routine is helped by the pool's workers, which a collection has stopped.
- What X153 leaves of D80 (an application before its declaration is elaborated): a mode whose bound is a routine of its own
  applied through the declarer of another mode declaration (`MODE Pair = STRUCT ([1 : 2] INT a, Arr b)` applied
  before `Arr` is declared) is not looked at: no warning, no failure, the routine of the bound is made where it is
  applied (`plan/scratch/x153/t4/p_mode_inner.a68`).  A module declared in a range of a session's input is refused
  anyway (`E-MOD-15`).  The order of the tests at an access clause (X167): every call through which the clause
  invokes a module of a range, those in the heads included, is tested before anything is invoked, where LB 3.6.2.b
  takes the indication of a later call only when the modules of the earlier calls have been invoked (in
  `ACCESS A, B` with B not made yet, A's prelude runs before the failure by LB; every engine and both models of the
  generators of module programs fail before it).  To change in `early_tests` of the lowering and in the models of
  `tests/tools/mod-gen.py` and `modpub.py` together.
- What a program's start costs, the rest. X96 measured a start part by part (`doc/native.md`, "What a start
  costs"): a program that prints one line took 2.50 ms and 1756 page faults where a C program that does nothing
  takes 0.21 ms and 58, and 2.1 ms of that was the start of the runtime core, which this item had not named (it
  named the prelude elaborated whole, the routine values the native text stores and the descriptors in the data:
  0.06 ms for the first two, nothing for the third; the relocations of the whole executable are 7 µs). The core's
  own part is gone, and with X97 the collector's (it cleared every span of 256 KiB by hand when it took one, 64
  page faults for the first block of a size): a start takes 0.39 to 0.44 ms and 152 to 221 page faults, where a
  C program that does nothing takes 0.18 ms and 58. What is left, by size: what stands before `main` and behind it,
  the loader and
  the C library for an executable of 10 MB linked with the whole runtime (0.4 ms where the C program takes 0.2,
  146 page faults; without position independence 60 µs less); the program's own copy of the prelude (0.17 ms
  natively by the measurement of X96, 20 µs through C; its routine values are not that: with the 1771 stores of
  them cut out of a program's native text by hand, a start is as fast within the noise and has 4 page faults
  fewer of 229, 2026-11-21).
  The compiler built by the bootstrap compiler asks the system for 450 MB to compile such a program
  natively where it asked for a gigabyte (X99; "What X99 leaves" below has what is left of it).
- The collector's memory, what X97 left (`doc/native.md`, "Where the heap's memory comes from", with the figures and
  the range of each). Huge pages for the arenas: memory that grows would come 1.3 to 2.5 times faster, and they are
  not asked for because a huge page is resident whole at its first touch (128 workers that allocate a little each
  held 153 MB so, 13 MB without); a unit of 2 MiB that one owner fills (a thread's own unit, a large block) could
  ask, if a table says it pays. A fresh page that is read before it is written costs two page faults: taken away for
  the blocks of the size classes and for blocks that hold pointers (they are touched when they are handed out), left
  for large blocks of plain values, which a program that reads a row before it fills it meets (1.09 to 1.52 of the
  time of before with one thread, 1.2 to 2.3 with two, 0.9 to 1.6 with four), and for rows that hold pointers made
  before a program's first collection. In one harness (rows of words made first, collected three times while they
  are made) the collections take 27 to 29 ms where they took 21 to 24, and 22 to 23 with a collector of the same
  instructions for one thread: not found why (`build/validation/x97/tables/names_builds.txt`). Many threads that
  touch fresh memory at once wait for each other in the system, not at the allocator's lock any more: at 128 threads
  the time is a ninth and the system time summed over the threads eleven times as much. A granule counts as used as
  a whole, so a block on a granule of which little was used is cleared as far as it is asked for. Rows that are
  taken again are cleared by hand at every taking, which reads their old contents in where they are not in a cache:
  128 copies of a program of tasks at once take 74.7 s for 65.7 before, where clearing large blocks by stores that
  go past the caches took 45 s (and 0.81 s alone for 0.74, 41 µs for 8 for a row taken again at once) and giving
  everything back 50 s (1.42 s alone), both measured on the collector as first built: a rule for which blocks are
  cold would have both ends. A large block made ready (cleared, touched) outside the allocator's lock: a program of
  tasks was 1.8 times as fast at sixteen workers (0.77 to 0.80 s for 1.40 to 1.43) and 2.2 times at 64 and at 128
  (1.62 to 1.66 s for 3.57 to 3.72), and at 128 workers it held 345 to 358 MiB where it holds 84 to 98 with the lock
  around it and held 112 to 121 before X97 (at 64 workers 134 to 166 MiB for 32 to 39, and 63 to 75 before), because
  its workers then have their rows at once and the allowance until the next collection goes by what is alive; with a
  rule for the allowance where many workers hold large blocks it could come back. Under a limit on addresses or on
  data a program of blocks of mixed sizes is refused earlier than before (141 blocks for 268 at 128 MiB, 1861 for
  1995 at 1 GiB): an arena reserves its addresses ahead and a block of 4 MiB or more cannot lie in them; a block of
  its own that is refused could take a free run, and the last arenas could be smaller. One call of the system that
  makes the pages of a large block (`MADV_POPULATE_WRITE`) in place of a write a page: 72 ms for 79 on 256 MiB of
  rows of words in a first look. A refill of a thread's cache takes the lock for four blocks in the classes from 8
  KiB on, as before. A thread's cache is the collector's by a pointer that outlives the thread, and the sweep reads
  it (old: R0.2; seen in the review's harness on both builds); nothing in the runtime ends a thread that has
  allocated, and nothing says so.
- What X98 leaves (the tools of the bootstrap stage take the text of a file in one block; `doc/bootstrap.md`,
  `doc/validation.md`). A text with a byte beyond ASCII is read a byte a system call as before: the bootstrap
  compiler's library decodes it and decides what a text is that is not well formed (`61 80 62` are two
  characters for it, `61 ff 62` one), and a decoder of our own would have to be shown equal to it; of the
  131 354 files the slice compared, 705 are such, none of them an ALGOL 68 text of the repository. Since
  X114 the tools and the prelude's books read a file that tells no size to its end; since X151 the reference
  interpreter's `fopen` reads a pipe or a named pipe as the program asks, as the compiled engines do.
- What X99 leaves (what a tool of the bootstrap stage asks of the system for a compilation; `doc/validation.md`,
  "What a compilation asks of the system"). Half is gone; of the 450 MB that a native compilation of a program of
  one line still holds (322 through C, 247 for the reference interpreter), by size: the linked program and the
  results of the passes are given as values to the nine passes and to the emitter, a copy a call (63 MB in every
  tool that runs them all), and each pass takes the rows it reads out of the program at its head, a copy again
  (some 40 MB). A pass that took the program by its name would save the first under the bootstrap compiler, and
  would cost the compiler that PA/68 builds a copy of the rows at every pass, which it does not make today (there
  a value handed on is not copied, and a value taken from a name is a snapshot). A program whose rows are names
  of rows that are made once would cost neither: it changes the central mode of the front end and the head of
  every pass, and is a slice of its own with a review of its own. In the native emitter: the chunks of the
  routines are values, as the bodies of a parallel map must yield them, and are copied five times on their way
  into the text (38 MB); the buffers double on their way (28 MB); the comment of every instruction is put
  together from strings with the path of its unit in each (20 MB where the prelude is named by a path of 52
  characters, and the length of that name is paid for: 21 MB lie between a name of 23 characters and one of 52,
  and 34 MB more between 52 and 120, which is why the cost check names its texts as the harness does; before X99
  the two steps were 72 and 73 MB); the names of the modes are put together by `+:=` (15 MB). The rest is the
  front end's own rows and its tables that double. What only another design gives: every figure here is the
  standard prelude, compiled again in every compilation (a program of one line costs what the prelude costs); a
  prelude kept in a compiled form is a design of its own, and the owner's. A collector or an arena for the tools
  of the bootstrap stage would be the bootstrap compiler's library's affair, not ours.
- Met by X99 and its review, all old, the same before and behind it, each with its program. (a) Done (X146: the
  signal of a file that may not grow is held back around the runtime's writes). (b) A
  user's unit in a file whose name begins with `input ` and whose
  module begins with `SESSION`, given with `--prelude`, is taken for an input of a session by every tool: it is
  elaborated though nothing accesses it, and what it does not publicize is seen; and a program in a file named
  `pa68i session` has its modules elaborated at the start and no postlude. (c) A module given to a session with
  `--prelude` is elaborated before the first prompt by the compiled session and with the first input by the
  interpreting one, which does not elaborate it at all where no input comes (what the module writes while it is
  elaborated tells the two apart; `tests/repl/prelude_module.in` has a module that writes nothing). A first
  attempt of the interpreting session for the preludes alone, as the compiled session has, was built and not
  landed (X110, 2026-11-21): it is one more compilation of the preludes at every start, a third more page faults
  for a session of three inputs and a compilation where no input comes (`toolcost-check.py` refused it); to ask
  first whether a unit beyond the standard environment is given by lexing the preludes is no cheap form either
  (the standard prelude alone: 23 000 page faults and 92 MB at the bootstrap stage, ten times what a session with
  no input asks for).
- `language-algol-68` (its own repository, public): a first load in Pulsar or Atom (the tests run on the
  tokenizers outside the editor). The proposal to GitHub's Linguist is prepared and not submitted: the grammars
  pass Linguist's own compiler without an error or a warning, the entry in `languages.yml`, the heuristic for the
  shared extension `.a68` and the samples are on a local branch; it is submitted when release 0.3.0 is made, and
  confirmed with the owner then (the owner, 2026-11-28, D101; the package's `VEC` is pushed), since the package
  refers to PA/68.
- The skill for Claude sessions that write programs with PA/68 (`skills/pa68`, decision D84): `make install` puts it
  under the prefix (`share/pa68/skills`, X135; `skills/README.md` says how to import it), and it names the tools
  without a prelude, which they find beside them (X134). It reaches a program's command line through the GNU
  compatibility prelude: to follow when PA/68 has a command line of its own. What it shows is held to the engines by
  `make check-skill`; what it says in prose is not, and every change that alters a rule it states (a new refusal, a
  cost, a meaning) reads it.
- The checks and the tools of the system. The checks run every program under the
  recipes' stack limit of 8 GiB; a program that PA/68 has compiled and a user starts from a shell has the
  shell's 8 MiB, so a deep recursion that passes in a check ends with `resource exhaustion` by hand (the tools
  of the bootstrap stage ask for their stack themselves since X91, and `make check-limits` runs the README's
  first program under a shell's limit; whether a compiled program should ask too is open, and so is a run of
  the other documents' command lines as they stand: `doc/options.md` has its own run by `make check-options`).
  The command line itself was written down by X92; since X93 every tool refuses a switch it does not know and
  answers `--help`, since X141 the check names that switch nothing are refused, since X142 a pragmat sets the
  checks, and since X143 the run wrappers hand the words behind the program's file to the program.
  The whole check has doubled in five days: 355 s on 2026-11-18, 536 to 562 s on 2026-11-21, 632 to 759 s on
  2026-11-22 (with other runs beside it). Measured target by target (the nightly times each target alone): the 34
  targets that the table of 2026-11-17 has took 528 s then and 969 s on 2026-11-22; `check-limits` 16 to 288 s,
  `check-lib` 89 to 163, `check-opt` 31 to 89, `check-ffi` 61 to 82, `check-repl` 40 to 51, and new targets
  (`check-start` 28 s, `check-native` 27, `check-skill` 16, `check-options` 11). The first half of the check was
  twice the second (12 and 6 minutes in a validation). V11 ran the full-output check's programs side by side (91 s
  to 7) and the rows check's compilations (93 s to 69: the rest is the interactive engine, which compiles each of
  its 906 runs), and put `check-lib` into the second half. Not yet read line by line: `check-lib` and `check-opt`.
  `tests/tools/repl-check.py` given one `.in` file where it wants a directory runs nothing and ends with 0 (met by
  X154).
- The nightly matrix as the standing gate (`make nightly`, `tests/tools/matrix.py`): it runs on main behind the
  day's batch of landings and behind a batch meant to make a release, never on a schedule (D82), and every
  disagreement of its report is read before the next day's landings. New language constructs go into the program
  generator as well as into the tests.
- The foreign interface (`spec/foreign_interface.md`, whose section 12 says what is implemented): every scalar,
  the libraries, names and rows as parameters, structures by value and the `FOREIGN` mode are there (F1 to F4).
  C objects are read as values and taken as names (F5), and the library has the texts as C takes and gives
  them (`CTEXTS`, SL4). A C function is a pure routine where the hole says so (`NEST PURE C`, F6a), and for one
  that may wait (`NEST BLOCKING C`, F6b) neither a collection waits nor the other constituents of a parallel clause.
  A compiled program's read of the standard input is such a wait too (F6b-3). The slices to come, in this order:
  the runtime's other waits get the bracket of such a call, which they lack (a read of a descriptor that is a pipe:
  the reader keeps a place in a table that another constituent may move while it waits; the session at its
  prompt; the reference interpreter's reads): a collection and the other constituents wait with them; a jump
  out of a parallel clause waits for the functions of the constituents it leaves also where nothing of what it
  leaves was lent to them (the compiler can know that for arguments that are the constituent's own or of the
  heap), and lets no other constituent run meanwhile; callbacks; then the bootstrap modules on the final mapping, and the chapter as a revision candidate of
  the Foundation Specification. Open behind the zeros of X100 (the bytes of a C function's arguments that are no
  value): (3) Through C the copy of a value with such bytes is made by the runtime, a call for every such
  argument, because the C compiler was seen to undo a clearing that it could see; that it hands over byte for
  byte what a function it cannot see into wrote is relied on (a long double as a structure of itself, a
  structure in registers as it lies in memory), and `tests/ffi/padding.a68` with the generated calls is the
  judge. The remedy, should a compiler do otherwise: the words of the eightbytes of a structure of at most
  sixteen bytes as scalars.
  (4) The pass over a value with several runs of such bytes, or a run of more than eight, takes 1 to 3 ns an
  element where one short run takes 0.22 to 0.45 (5 ns where every element is written), and through C a value
  with such bytes by value pays a call of the runtime for its copy (8 ns for a structure of sixteen bytes, 16
  for a long real; point 3 says why the copy is not made in the C text). (6) A `CHAR`
  variable that was never assigned is a blank in a compiled program and a null character on the reference
  engines, so a C function that is handed it reads different bytes (old; the review's `undef1.a68`). (7) What a change
  of where row values lie must keep: a row value handed to a C function is today always a block of the
  collector (the copy of a dereferenced name, `pa_copy_d` natively and `copy_K` through C; a display; a row lent
  by the effects pass is never handed on whole, only read in place), so the scope the emitters give it ("the
  program's own") and the collector's answer agree, and the two planted defects of X100 that give it the
  primal scope cannot be told by any program (X102 tried a parallel loop's bodies at 4 and 128 workers on both
  compiled engines, with and without the optimiser). A change that puts such a copy on a data stack, as X80 did
  for the elements of local rows, brings that test with it: bodies of a parallel loop at more than one worker that
  stain a row of their own and hand its value to a C function that reads every byte. (8) An assignation to an object of C's looks at every run of such bytes
  of the object, whatever field it assigns: 7 to 9 ns for an object of eight runs (X153, the second review); the
  runs of the field assigned would do. (9) The reference engine writes a C object back to C at a call only: an
  object assigned and given to no call afterwards is not seen so by C (a library's destructor at the end of the
  process reads the old values, where the compiled engines have stored them; old, the second review of X153's
  `i08_atend`). (10) A structure with padding that the native code copies to the stack for a C call has its
  padding cleared by narrow stores over the word it has just copied, and the callee's load of the whole word waits
  for them (store forwarding stalls, about 15 cycles a padded word): copying each eightbyte through a mask and
  storing it once made a loop of two calls with a 40-byte structure by value 21 % faster (1.150 to 0.904 s, about
  25 ns a call) and one with a long real on the stack 8 % (the xorz study of 2026-11-28, by edited native text).
  The emitter's stack copies (`emit_call_at`), `tests/tools/cpad-check.py`'s patterns and a cost check would change
  with it; the runtime's `pa_x_c_value` on the C path has the same question, not measured. A row value copied for a call
  marked BLOCKING (X153) is lost where a jump leaves the constituent inside the call (the code behind the call,
  which gives it back, does not run): a malloc's block for every such jump. A module's interface description is
  not a file yet, so the libraries a module needs reach a program only because it is compiled with the module.
- The Standard Library Corpus (decided 2026-11-10): a library of PA/68 text of our own, reached
  through an `ACCESS` declaration and never linked implicitly, with the C library as the map of
  what to offer and not as its implementation. Its routines choose serial, parallel or concurrent
  execution from the size and shape of their arguments; those that gain from the parallel
  extensions come first. Begun with the kernels for searching and counting and the texts built on
  them (SL1), then the texts made of texts (SL2: `split`, `lines`, `words`, `join`, `replace_text`,
  `translate`), the classes and the case of characters for all of Unicode (SL3: `CHARS`) and UTF-8 with the
  texts of C (SL4: `ENCODINGS`, `CTEXTS`). Next in
  it: comparing texts without regard to case (the case foldings of the database) and the mappings
  that depend on a language, the same searches
  for rows of other modes (one text per kernel, written out per element mode as the prelude is),
  sorting and searching sorted rows, POSIX patterns, the encodings. With it every operator and
  standard function for the double-double types of the math modules.
- What the kernels' piece routines cost: the plain loop over characters takes 2 ns a character
  (a bounds check and a load each); the vector forms belong to the optimiser's deferred items.
- Measured with SL2 (2026-11-12), costs of the engines that the library pays: the assignation of a row costs
  75 ns whatever its length (a trim to a trim of five characters; a loop does it in 15), and a row of 128 MB
  costs 0.11 s to get from the system before a character is put into it, at any number of workers (its pages
  are touched for the first time by one of them). The second bounds every routine that yields a long text.
- The reference interpreter at its first stage keeps what it allocates (a kilobyte for a turn of a loop with a
  subscript, 5.5 for an iteration of a `DPAR FOR`): the tests with long rows are sized for it, and the largest
  takes 30 GB there.

## How a change lands

A slice is built on a worktree of the last commit, verified there (style, goldens, corpora, the
A/B against the previous build, `make check`, both fixpoints, a fuzz run), applied to the
repository and verified again before it is committed and pushed. The refactorings of the style
review change spelling, never elaboration: their emitted text is byte-identical before and after.
A restyle of the prelude text itself renumbers the IR goldens (identical once every number is masked)
and is verified by the fixpoints and the full check instead; `make check-prelude` guards that the
generated prelude is the regeneration of its sources.

A slice that lands leaves this document: its entry goes to the top of `CHANGELOG.md`, a few sentences long, and
what it has left open stays here under "Next". The entries of the change log are shortened as they age (a line
after a few days, a line for a work package later); the full account stays in the commit's message.
