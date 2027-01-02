# PA/68 roadmap

*ALGOL 68 is dead. And we have killed it, with our compilers that were never finished.*

What comes next, and by what the releases are reached (last update 2026-12-28). What has landed is in
`CHANGELOG.md`, the long account of each change in its commit message. The normative basis is the Foundation
Specification in `spec/`; the implementation documents are in `doc/`; the checks that gate every commit are in
`doc/validation.md`. Every open item begins with the release it belongs to.

## Where the project stands

PA/68 is self-hosting: stage 0 is compiled by GNU Algol 68, stage 1 by stage 0, and stage 1 reproduces itself through
both compiled paths (`make stage1 check-fixpoint`, `make stage1-c check-fixpoint-c`). Four engines run one typed IR
and agree on every test program and corpus, and with Algol 68 Genie and GNU Algol 68 on generated programs; the 190
programs of the MC ALGOL 68 Test Set are checked against a table of outcomes (`tests/mcts/expect.txt`). Modules are
compiled separately with interface files (0.3.0); the runtime and the native code use the processor's vector units,
and `VEC` storage can lie with simulated devices that compute whole rows (0.4.0) and with OpenCL's and CUDA's devices,
placed by a scheduler of shared memory, a computation divided with the host's workers (0.5.0, published 2026-12-06).
Since 0.5.0: two independent reviews of the front end's rules found no soundness defect behind their repairs (pure
routine texts and deterministic bodies, X204, X205, X209; declarations without a declarer, X211); an exhausted stack in
a task is that task's failure (X203, D115), and a program says the stacks it needs (X210, D117); D80 holds across a
module's boundary (X202); the bodies of `DPAR FOR` loops run on a device by their OpenCL C or PTX text (V7a to V7d). C
functions call back into a program (X215), and every engine finds a program's C libraries as the system's linker does
(X235); a jump out of a routine that a file keeps, where it fails, names where the routine was set (X242), and `event not
mended` the program's call and the place in the file (X241c). The reference interpreter is built for WebAssembly (W1).

## Releases and version numbers

The project has reached Alpha, `0.1.0` (2026-11-27), and released `0.2.0` (2026-11-28), `0.3.0` (2026-11-29),
`0.4.0` (2026-12-01) and `0.5.0` (2026-12-06).
From here to a first release it passes two more stages, each with the conditions that close it (decided 2026-11-11):

| Stage | Means | Reached when |
|---|---|---|
| Alpha, `0.1.0` (reached 2026-11-27) | the first numbered state: what the tools accept is sound as far as we know, and a build can be named | the soundness corrections under way have landed; `make nightly` is the standing gate; the tools install into a prefix (`make install`) and answer `--version` |
| Beta 1, `1.0.0-beta.1` | the language is closed and sound: a program that is accepted keeps its meaning from here on. The promise covers the language. A name that a library module publicizes keeps its mode and its meaning. What `CHARS` says of a character, and where `words` divides a text, follows the version of Unicode that `unicode_version` names. A later release may add names to a module, and a program that accesses the whole module may then be refused or identify the new name | every construct of the Foundation Specification is implemented or excluded by name in a conformance statement; the foreign interface (`NEST C`) and modules with visibility through `ACCESS` alone and interface files are there; the third generator `VEC` is there, with its layer for the libraries of graphics processors (equal to `HEAP` where none is attached) and vector instructions for arithmetic on rows; no soundness defect of the deterministic extensions is known, and an independent review of the front end's rules has confirmed it; the diagnostic codes are frozen, and so are the names that the library's modules publicize, with their modes (`tests/library.frozen`); the nightly matrix has been clean for fourteen nights in a row with no disagreement between the engines |
| Beta 2, `1.0.0-beta.2` | the toolchain stands on its own: someone outside the project installs it, writes programs and reports against a version | selective import (`ACCESS TEXTS [split]`), which makes a program immune to names that a module gets later, and which lands before the library grows; the first complete cut of the standard library, with a mathematical library of our own and the double-double operators; the bootstrap needs a C compiler only (a snapshot of stage 1 as C text), no longer GNU Algol 68; one driver with stable options and the users' documentation; the repository is public, with a changelog and the issues open; a published performance baseline gates regressions |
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

- [0.6.0] `VEC` is completed (decisions D87 to D90): the changes of V8 below. The Beta 1 work below that has
  landed by then goes with it.

### The reference interpreter on a page (D128; what is built: `doc/web.md`)

- [0.6.0] Publishing the page: the web package (`make web-package`) attached to the release and the workflow started by
  hand (Pages is enabled); then the README's section “In the browser” gives the address. All of it is the owner's.
- [later] A collection for the C path, or for the browser's engine alone: the browser's engine never collects (the C
  path does not, `doc/cabi.md`), so transput, the prelude's routines interpreted, fills its 4 GiB after some 35 000
  lines printed or 6 500 lines read (plain calls: 8 million); and every run reads the standard prelude again (0.15 s
  of a short run). Its front end nests less deep than the command line's 1024 brackets, by the engine's
  own stack.

### `VEC` towards Beta 1 (`spec/vec.md`; what is built: `doc/vec.md`)

- [later] Bodies that stay on the host though a device could run them: one with a `SKIP` that is voided, without `--opt`;
  one that reads through a name chosen among several variables; one that takes a field of an element of a row of
  structures (`f OF s[i]`).
- [later] Loops that a device with shared memory gets by copies though they could run in place: the body asks `LWB`, `UPB`
  or `ELEMS` of a row variable, which is copied to the heap for it; or one short row stands beside long ones, and could be
  copied alone.
- [later] Behind V8h: a `VEC` row that loops in two routines read is made on the heap, since the table of sites has one place
  for a row's readers, so a device that shares memory computes both loops by copies; so it is for a loop inside another
  loop's body, and with `--opt` for the copies of one routine that is handed several others. Two loops over one row are the
  ordinary program.
- [later] While a durable callback lives, a row whose name the program hands on is copied for every loop and every call that
  would read it in place. That copy lies on the heap, also of a `VEC` row, where a device with shared memory alone and the
  library's operations do not reach it.
- [later] The child of a fork has the rows that lay in shared memory: today it ends where it touches one.
- [later] A row on the stack is out of every device's reach, though the layer copies what lies on the heap: the elements
  could be packed from the stack as well, since the creator of the loop waits.
- [later] A loop beyond the longest launch that a device's system allows (`limits.launch_time`) could be cut into launches.
  What such a system leaves of rows in shared memory when it ends a kernel (Linux, the card drives a screen) is not known.
- [later] A result that the host makes gets its block cleared, though a map writes every element as the device does. From
  4 MB on every result has a mapping of its own, made and given back, but for one that is kept. And `a * 2.0 + b` copies the
  row `b` for the operation, so that it lies on the heap (`effects.a68`, the rows lent to a call).
- [later] A driver that hands over fewer of a loop's marks than its kernel counted is not told. The kernel could add a mixed
  value of every marked number into the head's fourth word, which is free, and the host sum the list again. It must be
  no plain sum: two marks moved against each other leave that as it was.
- [later] The 64 loops that `vec-check.py` has declined side by side share no home any more under a hash of the low bits,
  since their entries became smaller.
- [later] The report of a driver's backend has no count of the device's buffers in use at its end, as the simulated
  device's has. The checks of bodies tell buffers that are never given back (the stand-ins' word `held`), generated
  programs do not.
- [later] A device without binary64 that OpenCL shows is set aside when it is attached. It could keep the loops of integers.
- [later] A program that is shorter than a device's verification leaves no facts, and the next one begins again. The
  verification could go on behind the program's end, as the processor's measurement does.
- [0.6.0] V8: the precision of every mode on devices: the correctly rounded functions, and `**` of two reals. (The host
  computes the iterations a device marks, and those alone.)
- [Beta 1] FP8 and FP4 on devices. Until then the host computes the loops that use them.
- [Beta 2] One shared memory over several devices of a library, with read copies, moves and eviction across devices (the
  scheduler's part, D90): it needs a machine with several cards of which the host may touch managed memory while a kernel
  runs.  Then sums and maps divided among devices, and rows larger than one budget.
- [later] A loop divided among devices copies the captured rows to each, whole: a row that a loop reads again and again is
  copied each time.  No part goes to the host, whose workers would bring about three in a hundred.
- [later] What the choice of a place does not foresee: rows whose way to a device pays only after several turns of a loop; the
  way home of a result that the program reads; a build that goes on beside the host's turns.
- [later] Scattered marks made cheap: the operand's granules stay on the device where the host has read them
  (read-mostly advice), and the host's values reach a result on the device by a list and a small kernel, not by moving its
  granules home and back.
- [later] Routines handed to a loop that stay the host's: one that takes a row or a name, that makes a row, or that calls
  itself. And the kernels of the library (`first_where` and its kin), which hand out a few long pieces: a device would need
  another loop for them, an iteration an element.
- [later] `long_max_bits` and `long_long_max_bits` of the GNU prelude have 64 bits set on every engine and device, though
  the modes have 128 (GNU Algol 68's `LONG BITS` has 64): what they should be is not decided.
- [later] An operation of the library with one element that a device would not give is computed whole by the host: a part
  redone would pay only under `--check=no-real`, where a program goes on behind such an element.
- [Beta 2] Bodies beyond V7: pieces of a body whose working set exceeds the budget (it reads every captured row whole),
  co-execution of a body, `COMPL` and structures as value modes.
- [Beta 2] Texts of bodies on devices: equal texts of several loops are built once each.
- [Beta 2] OpenCL's fine-grained shared memory (SVM) as a domain: no device here offers it, and POCL has no checksummed
  item in `contrib/download_prerequisites` and conda-forge's packages do not load as fetched: our own POCL is a slice.
- [Beta 2] CUDA's `where` and `advise`, and with the advice the facts a host's fault costs (`shared.host_fault_*`) and
  the device's own `rate.split_lat` in its record (`doc/vec/backends.md`, "The CUDA backend"; `doc/vec/offer.md`,
  "Co-execution").
- [Beta 2] The scheduler's models (`doc/vec.md`): each offer decided alone; the kept part beyond the budget holds a
  map's result's leading granules (operands first, to be weighed); co-execution of pieces, of devices with memory of
  their own, of a map over a trim.
- [later] `LONG REAL` and `LONG COMPL` on a device (`spec/vec.md` 10), bodies through the C path; HIP, Level Zero and
  Metal after 1.0.0; ports to Windows and macOS are earmarks, not scheduled.

### Beta 1: the gate

Beta 1 promises that a program that is accepted keeps its meaning from here on. The conditions of the table, each with
what it still needs (the items are under their areas below):

- Every construct of the Foundation Specification implemented or excluded by name in a conformance statement:
  `spec/conformance.md` (Draft 1) becomes final. Decided (2026-12-21, 22 and 25, D131 to D134, D140, D141):
  - excluded by Foundation Amendment 6: a unit's own profile; renaming in a call goes from Companion M;
  - left out of Beta 1 and said in `doc/differences.md`: the six refusals below that may be lifted later, diagnostics
    as JSON, `-Werror`, recording and replay, the strengths and classes in the dumps, variables in a debugger through C
    and in sessions, and that programs compiled through C give no memory back;
  - built since: everything that was to come before 1.0; `spec/conformance.md` marks no row “not provided”.
- The foreign interface and modules with visibility through `ACCESS` alone and interface files: there (callbacks:
  X215, D119, D120; the collector's caches of threads that end: X229); the chapter of the foreign interface is a
  revision candidate, held against the engines rule by rule (X271).
- The third generator `VEC` with its layer and vector instructions: release 0.6.0 (V8, above).
- No soundness defect of the deterministic extensions known, confirmed by an independent review of the front end's
  rules: the reviews are done (2026-12-11 and 2026-12-12; X204, X209 and X211 repaired their findings). Where engines
  still differ at the foreign interface, the chapter says so: a NaN's payload and things that overlap (its §12.2), and
  the libraries of an engine that loads them (its §12.12; [Beta 2] under Foreign interface, below).

  Legal programs that are refused (calls of row elements in bodies, the routine bounds in bodies) may be accepted after
  Beta 1: lifting a refusal keeps the promise.
- Nothing is accepted by accident: what the compiler took and no text allows is refused, and what the Report leaves open
  has its sentence in the manifest (X280, D143).
- Fourteen clean nights in a row of the nightly matrix (D82: it runs behind each day's landings): the count
  stands at eight. A step that failed in the check's own script does not break the row where its cause is shown, the
  script is repaired, and what it left out runs clean on the same commit and build (D139).

## Open items, by area

One to three lines each, what is open and where its details are. What has been done is in `CHANGELOG.md`.

### Language and front end

- [Beta 2] A compile-time warning where a `FUT` variable declared without a computation is awaited with no assignment
  that can come between, as `W-before` does for D80 (D126; X227 made such an `AWAIT` `F-undefined-value`).
- [Beta 2] A mode whose bound applies the mode again is a routine whatever branch is taken (`spec/manifest.md` 12):
  applied before its declaration it fails by D80 also where the branch is never taken; making such bounds at the
  beginning of their range would lift that (the conformance statement names it). Such a mode is refused in bodies and
  in modules compiled apart.
- [Beta 2] Calls in a deterministic body: through a row or field variable of the body's own (`rs[1]`, `g OF h`) or a
  second name of an element (`PROC h = fs[1]`) taken, through an element of a row identity is `E-EFF-4`: to agree
  by accepting.
- [Beta 2] The primary of a call is settled in a weak position, where the Report has a meek one (RR 5.4.3.1.a): a choice
  that has its `PROC` from a routine variable alone, `(c | v | g) (x)` with `g` a `PURE PROC`, is `E-MODE-112`.
- [Beta 2] A routine text called where it stands whose call yields a pure routine (`PURE PROC INT: INT: v + 1` where a
  `PURE PROC INT` is required) is held to purity itself, in the coercer and the effects pass alike. Refused too much:
  `PURE PROC INT f = PURE PROC INT: (n +:= 1; g)` is `E-PURE-1`, and a unit `INT: v + 1` of a `DPAR` where an integer or
  a union is required is `E-EFF-4`, and runs in parentheses. To do: an ordinary mode for a called text, and a node of
  its own for such a unit. What runs today must keep its result (`tests/run/dpar_called_pure.a68`,
  `dpar_called_over.a68`): the rule that a routine over what a body holds is not the body's result (D69) is not to come
  with it.
- [Beta 2] A pure routine or operator that calls only itself is refused (`E-PURE-3`) where a neighbour of its joined
  declaration is no pure routine text (`g = sq`, or a text that is called there), although Foundation 6.2.3 lets it form a
  group of its own, a `PURE OP` above all.
- [Beta 2] The test for an application before its declaration comes without its warning (`W-before`) inside a deterministic
  body or a pure routine text, for `INT a = b; INT b = n` as for a text that is called.
- [later] A routine over a variable of the outermost level that a body holds, made inside a pure text that is a value
  itself, is accepted as the body's result, where the same inside a routine is `F-scope` (D69). Its result is right: this
  stays.
- [Beta 2] A mode whose bound is elaborated as a routine, declared outside an `ASYNC` clause or a pure text and
  applied inside, is `E-EFF-100`.
- [Beta 2] A packet compiled apart writes an identity whose source is a cast of a routine, or a clause that yields one, as
  a hole: compiled whole, the optimiser puts the routine in place, so `interface-check` differs
  (`tests/sep/second_names_cast`, `tests/sep/text_sources`).
- [Beta 2] A refusal said more than once: a value in the bound of a mode declared outside a body (once for every
  application), `E-EFF-2` of a united value in a body. `W-separator` and `E-SYN-34` contradict each other on `(1, 2;)`.
- [Beta 2] A program's own profile by its pragmat (`PR profile ... PR`; a module has none of its own), a session and the
  module facility in the Report profile (the profile is a switch for a whole compilation); `E-MOD-5` stays unissued until
  then.
- [Beta 2] `--fold-sizes` folds declarers and denotations; the identifiers of the standard environment with more sizes
  (`long long long max int`) stay undeclared, and an interface does not record the switch.
- [later] A `FILE` value made inside a deterministic body or a pure text (`REF FILE f = HEAP FILE`, a pure routine
  yielding one) is not `E-EFF-2`: only identifiers are judged. No way from it to transput was found (`E-EFF-4`, `E-CAP-1`).
- [later] The front end's costs that grow faster than the text (a chain of structure modes, for which the native emitter
  takes many times the front end's storage, `E-ID-7`'s pairs of operators, a mode nested deep): `doc/bootstrap.md`, "Where
  the tools' storage grows".
- [later] `pa68nc --point -c` refuses a program that begins with a label named `MODULE`: it is taken for a module text.
- [later] Three legal forms are refused: `FLEX M x` with an indication `M` for a mode of rows (RR 4.6.1.g); the bounds
  of a declarer in parentheses, `(1 : 3) INT x` (RR 9.4.1, style ii); and rows of different modes beside a `SKIP` as the
  operand of `LWB`, `UPB` or `ELEMS` (RR 10.2.3.1.a, 3.2.1.e; `tests/run/fail_strong_only_rows.a68`).
- [later] A conformity clause whose specifiers name two spellings of one mode (`PROC (STRING) VOID`, `PROC ([] CHAR)
  VOID`) never chooses the second: a warning for a specifier no value can reach (X225's review, F3).
- [Beta 2] Under `--gnu`, `ANDTH` and `OREL` differ from GNU Algol 68's, where every operator binds more tightly and the second
  operand is elaborated only where the first leaves the answer open: `i <= UPB a ANDTH a[i] = 1` is `F-bounds` here.

### Modules (`spec/modules.md` section 10 has the list)

- [Beta 2] Selective import (`ACCESS M [x, y]`, `spec/modules.md` 4.3; `E-MOD-4` with it) is not built. It is a condition of
  Beta 2 and lands before a module of the library gets a new name (decision D147). An import has no renaming.
- [later] `W-hidden` says nothing of a priority: no module of the library publicizes one, and `make check-library` refuses it.
- [later] What the front end does for the access clauses of a program grows with the square of their number (found with X283's
  shape of `lookupcost-check.py`; seen from some thousand clauses on).
- The interface writer (`src/backend/interfaces.a68`) reads the tokens of a module text without passing over pragmats:
  `MODULE PR ... PR M = DEF ... FED` compiled with `-c` is refused (`E-MOD-21`, "no module text"); X220e mended the
  link's and the skeleton's scans.
- [Beta 2] `E-MOD-14` where an access clause invokes in a parallel clause's constituent, a format text or a bound, and
  for modes and routine texts that stack modules hand on; `E-MOD-15` for a module declared in a session's input or a
  module compiled for itself, and for a packet publicizing a module in a session; `E-MOD-8` for two packets that refer
  to each other without a cycle of heads.
- [Beta 2] A format text over what the modules of an access clause declare has the scope of the place it stands in, not
  that of its necessary environ (`spec/modules.md` 10.4): kept by a module on the stack it is `F-scope`.
- [Beta 2] Separate compilation: the stack form across objects, a module a module compiled apart publicizes, a carried
  mode with a routine bound (`E-MOD-21`), the library as objects, interfaces inside objects, archives and the module
  map, imposed interfaces, keys that share a number (`E-MOD-20`), a carried text's positions.
- [Beta 2] An interface carries what a carried text only spells (the closure goes by spelling), and what the bounds of a
  publicized variable apply, though it writes none of them: a mode with a routine bound is `E-MOD-21` there without need. A later input of a
  session gets no `W-before` for an earlier input's jump.
- [Beta 2] A `POSTLUDE` in a unit of the standard environment (`MODULE GA68 = DEF ... POSTLUDE ... FED`) is taken, its names
  are not identified and it is never elaborated, in programs and sessions; a refusal would say so.
- [Beta 2] `MODULE GA68 = ACCESS M DEF ... FED` (an access clause in the head of a unit of the standard environment)
  reveals nothing on both session engines, where the same head works for a module given with `--prelude`.
- [Beta 2] D80 while a prelude is still being elaborated: a module invoked through a head whose definition its prelude
  has not reached yet fails with "calling an undefined routine", not the failure `spec/modules.md` 10 names.
- [Beta 2] The library's hints for undeclared names: none for operators, modules in Markdown form, a directory without
  an index, a module found as an interface; the generators of module programs do not make some shapes yet
  (`doc/validation/generated.md`, "Generated programs with modules").
- [Beta 2] Behind a comma that follows a mode, a priority or an operator, a declaration that begins with a mode
  indication (`MODE A = INT, A k = 3`, `OP QQ = (INT a) INT: a, FORMAT f = $ d $`) or `OP = =` is refused, `E-SYN-10` or
  `E-SYN-14`; behind a semicolon it is taken.
- [Beta 2] The front end's time doubles with every access clause inside another: 22 of them take four seconds. The token
  form of the module rule asks every revelation around again (`module_named`, `call_named`, `revealed_by` in
  `src/syntax/compilation.a68`).
- [Beta 2] The coercer's depths (`spec/manifest.md` 10, "Depths the coercer reaches") are told as a coercion or an operator
  that does not exist: a message of their own, or no limit.
- [later] A generator's bounds are listed one by one: a structure with two rows of the one before it, n levels deep, has
  2^n of them, and fourteen levels take the compiler seconds and gigabytes.
- [later] `E-MOD-3` is said twice for one clash where a head reveals two clashing modules and an access clause then
  reveals that module; identifiers do the same.

### Transput

- [later] The character and the binary mood of a file are set as the Report's routines set them, and no transput depends on
  them any more: to be taken out of the record, or given the refusals of RR 10.3.1.4.l, m.
- [later] A value that `put_bin` takes over the end of a line that `establish` bounds has a newline in the file there. When
  the file is read in again it is a character 10 among those of the value, which nothing tells from a byte.
- [later] A bounded book that is opened again after `put_bin` replaced the end of a line has a line longer than its bound:
  `set` refuses a position beyond the bound there, though the file itself has told it.
- [later] A stream takes a last line without a newline for a full line in `get`, `newline`, `newpage` and `space`. By the
  letter of the Report the logical end stands in it, as in a book in memory (RR 10.3.1.5.i): a `STRING` read to the end
  of the text would call the routine for the logical end, and its jump would lose the line.
- [later] A format-end routine that gives the file a format of literals alone is called once: behind the literals the
  Report calls it again (RR 10.3.5.b), PA/68 fails with "the format is exhausted".
- [Beta 2] The reference interpreter's reads of a pipe or a terminal hold the other constituents of a parallel clause,
  where the compiled runtime's reads let them go on (X151); at the first stage it reads a byte a system call.
- [Beta 2] A write that waits (a full pipe, a halted terminal) holds the other constituents of a parallel clause on
  every engine, also the one that would read the pipe; a read lets them go on.
- [Beta 2] A string's book is quadratic in its lines: every newline hands the whole text to the string
  (`pa68_hand_over`, assessment A-3).
- [later] Events the Report has none for (D32): a failing `open`, a failing read or write that a routine may have retried,
  an interrupt, a new size of the terminal, a timer, the end of a child process.
- [Beta 2] The prelude's tables of files and views never shrink (a `FILE` is an index the collector does not follow). A
  setter copies its view at every call (X124's `pa68_own_view`), so a loop of setters leaks a view a call, 626 bytes
  since X242; the remedy is to copy only a view that is shared, or to give views back, and either takes the loop's
  price with it.

### Native emitter and optimiser

- [Beta 2] A structure is moved word by word in the native text: one of a mebibyte is a quarter of a million instructions
  at every copy, and the text of a routine that moves a hundred of them ends the compiler. A loop or a call above some size.
- [later] Through C the C compiler's own time doubles with every level of structures or unions that name the one below twice.
- [later] A copied united value copies the rows it holds. A constituent of a union cannot be changed in place, so the
  copy could be left out: the run tests pass through C without it; natively it was not tried.
- [later] `putf` with a dynamic replicator, natively with `--opt`, is some per cent slower since X242: two holes without
  parameters are put in place at every replicator.
- [later] Through C a signalling NaN is kept through a `SHORT REAL`'s `-` and `ABS` and a `SHORT COMPL`'s `I`, `-`,
  `CONJ`, `RE` and `IM` only because gcc folds the conversions at `-O2` (`pa_fit_f` takes a double; a build at `-O0`
  quiets it: `doc/floating.md`, X230c).
- [later] Deferred optimisations: escape analysis, chunking under the floating-point policy, atomic elision, code moved
  out of loops (D80's test of a mark is taken at every turn: `doc/native/frames.md`, "What a jump over a declaration
  costs").
- [later] What the code PA/68 writes costs, as the shipped interpreter shows it (`doc/native.md`, X179): prologues, a
  structure given as a value copied twice, a field of a row element copied whole, small routines not put in place.
- [later] Through C a frame of more than 320 bytes is cleared by a string store (GCC writes the frame's `memset` as
  vector stores up to 320 bytes, `rep stosq` beyond): a short routine whose frame crosses it pays the string
  store at every call.
- [later] Frames and prologues (`doc/native.md`, X95, X129): shared places for texts put in place and for declaration
  slots; `emit_hole` and `raw_hole` split as `hole` was; a row's zero pattern in place; C padding by a masked copy.
- [later] The name of a variable is tested for `NIL` where it is dereferenced, assigned to or sliced, though it never is
  `NIL`. The test is left out where its bounds are asked (`a_variable` in `src/backend/amdsysv.a68`).
- [later] Maps and homes (`doc/native/loops.md`, "Packed loops", "REAL homes"): other element modes, a subscript of the
  control plus a constant, wider stores; homes for integral values and for values another routine reaches; the native
  text's comments made of strings, the emitter's `line` (`doc/native.md`, X79).
- [later] The optimiser keeps a routine that does nothing but fail out of its callers where it fails with the hole
  `transput error` (X121). With `event not mended` among them the frame of the routine that finds the next picture of a
  format would be 288 bytes smaller (`failing` in `src/ir/opt.a68`).
- [later] A program with a mode of 2^30 leaves (thirty structures, each of two of the one before) runs beyond two
  minutes on the compiled engines where the reference interpreter runs it (older than X225, which found it).

### Runtime and collector

- [later] What lies in the same part of a chunk as an iteration that takes long waits for it: the routine of a loop's body
  reads its bounds once. A bound that it reads at every iteration would let the rest go, for a load an iteration.
- [later] A loop that a device may run is measured alone: its other iterations begin behind the first ones, also where
  the device then declines.
- [later] A loop of many cheap iterations with a few dear ones at its end takes 6 to 10 % longer with two to four workers than
  before X273a (with eight and more it takes less): a chunk is not split while others of its loop wait, so the dear rest is
  given away late.
- [Beta 2] A task's stack that ends inside the runtime, a foreign function, an open group or a helper thread ends the
  program (D115, `doc/native.md`, X203b); the library's offers run kernels with frames of 44 KiB below that margin.
- [Beta 2] A recursion without an end through `PAR` fills the memory on the native engine (24 GiB in 17 s: every
  constituent has a stack of its own), where the end of a stack should end it.
- [Beta 2] The stacks of X210 (`doc/native/stacks.md`, "The stacks a program asks for"): the reference interpreter's
  depth in a `PAR` constituent, the thread of a started blocking C call, a stage-1 session's workers made before a
  program asks.
- [Beta 2] A future nothing can reach is stopped natively and on the interactive engine (Foundation 8.6 b); through C,
  which collects nothing, it runs on. A frame slot that holds one keeps it until the routine returns, and until it is
  found it takes idle workers before younger children.
- [Beta 2] A compiled session does not give the data stack back after an input that failed (six inputs with a local
  row of 200 MB exhaust it); a row too large for the data stack or the system is refused without a position.
- [later] Held lines that are lost loudly, with status 71: through C where the stack ends inside the output (a recursion that
  prints at every level: 18 of 64 sizes of the stack), and where storage is refused while a line is taken in. A look for
  eight kilobytes before the lock cures the first and is no remedy: the least stack on which a callback can print goes
  from 12 to 18 KiB (`makecontext`), from 14 to 22 (`sigaltstack`).
- [later] A standard output that a C function closes (`close (1)`) loses the lines printed later, with status 0.
- [Beta 2] Rows with elements that end at `max int`: the prelude forms `UPB s + 1` (such a text cannot be written,
  read or associated), `KERNELS`'s `first_where` and `last_where` form `hi + 1` and `lo - 1`.
- [later] Foreign code that names the runtime's internal entries is not supported (`doc/foreign.md`): a
  library that needs one (a plug-in) is refused at the link on every engine since X235, which cannot meet it alike (the
  stage-0 `pa68run` exports 82 of them, the stage-1 one none, `pa68i` all, a compiled program what its code pulled in);
  a hole onto one still reaches the engine's own (`pa68_gc_alloc`; exported by `pa68i` and the JIT host), and such code
  allocates undetected on two paths: from a thread of its own where no worker has started (X229 refuses such a
  thread only where workers exist: a test there cost every allocation 0.2 to 0.7 ns; the review saw the JIT's heap
  corrupted so), and on the main thread while a call marked `BLOCKING` has parked it, beside a collection (a fault).
- [later] A compactor for the heap (the owner's earmark; it would take a long copy of its own). And what these cost:
  the pool's walks at many workers, the heap's memory, the collector's domains, a start, the library's vector kernels,
  a routine not known at the call, the text routines.
- [later] `ARG` of a `LONG COMPL` and `**` of two long reals work with 400 bits for every operand: milliseconds a call, and
  through C storage that nothing gives back. So do `long exp` beyond 709 in amount, `long ln` and `long log` of what no `REAL`
  holds.

### Bootstrap stage

- [Beta 2] The bootstrap from a snapshot of stage 1 as C text (the table's Beta 2 condition) retires GNU Algol 68 and
  the stage-0 tools' costs with it (`doc/bootstrap.md`: texts beyond ASCII read a byte a system call, what a
  compilation holds, an interpreter that keeps what it allocates).
- [later] The reference interpreter holds every real in its widest format: it quiets a signalling NaN that it takes
  from C (the first stage a `SHORT REAL` one, the second every one), and the second stage takes a `LONG REAL` NaN from
  C through a double, losing the eleven lowest bits of its payload (spec/manifest.md 12; a NaN's bits are seen only
  through foreign code).
- [Beta 2] A session under `--supper` reads its inputs in upper stropping, as it compiles them (`int x := 3` is the
  identifier `intx`): only the program unit, a FILE, takes the switch.
- [later] A unit in a file named `input ...` with a module `SESSION...` given with `--prelude`, or a program in a file
  named `pa68i session`, is taken for a session's input (such a unit's prelude also keeps the labels and completers
  that `E-SYN-54` refuses elsewhere: X220f's review, F5), and so is a module the user names `Session` and digits
  (`labels_kept` in the parser: `a EXIT b` in its prelude draws `E-SYN-41` beside `E-SYN-54`; X239's review, F2). A
  prelude kept in compiled form (the owner's design).
- [later] An input of a session that ends in a semicolon is refused (`E-SYN-41` at it: pa68i puts `; SKIP` behind every
  input), where a program whose last unit has one is taken with `W-separator` (X239).

### Foreign interface (`spec/foreign_interface.md` section 12)

- [later] `[] FOREIGN` and `[] COMPL` as parameters of a C function (`E-FFI-2`: both are structures); a hole as the enquiry
  of a clause is told with the clause's code, not `E-FFI-1`.
- [Beta 2] The thread on which the reference engine makes a constituent's call keeps a stack of 256 MiB, whatever `PR task
  stack` asks for.
- [later] A hole onto a thread-local object of a C library is refused; lifting the refusal keeps the promise of Beta 1.
- [Beta 2] The reference engine lends a second call the storage of the first only where the second thing lies in the first
  one (X271): a call that waits with one field, and another given the structure, have storage each.
- [Beta 2] What the engines that load a program's libraries cannot do as a linked program does (`doc/foreign.md`, "Where the
  engines differ"): a library's `write` or `strlen` does not serve the runtime, what it loads itself (`dlopen`) finds the
  C library first, and an allocator serves its holes alone, so its blocks can meet the C library's. Starting the engine
  anew with the allocator preloaded breaks one of a fixed size and one that counts, so it needs the program's word.
- [Beta 2] Under the compiled session a row handed to C is given back by the program's own `free` where a hole names a
  library's: the text says `call free`. Remedy: a helper of the runtime for it.
- [later] An archive's member that defines a name of a native program's routines (`pa_r17`) or of the runtime
  (`pa68_sys_write`) is refused by the links of compiled programs alone ("multiple definition"); one that refers to a
  name of the runtime weakly finds it there alone; and a static library written in Rust whose code catches a panic ends
  such a program, because the runtime's copy of Rust's library ends the process at a panic.
- [Beta 2] In a session, a later input that names another hidden function of an archive's member that an earlier input
  linked links the member again (its constructor runs again, its state is another): the earlier object does not export a
  hidden function, so the later link takes the member anew (X235's second review, F5's edge; a function of default
  visibility is found in the earlier object).
- [Beta 2] The engines that load cannot load a library with more initial-exec thread-local storage than the loader keeps
  (a megabyte: "cannot allocate memory in static TLS block"), where the linked program runs (X235's second review, O4).
- [Beta 2] A library the linker finds through `LIBRARY_PATH` alone, with no `-L`: the linked program fails at its start
  (status 127), the engines that load cannot load it (status 3); with `LD_LIBRARY_PATH` set too every engine runs it
  (X235's second review, O5).
- [later] A compiled program pays a dynamic relocation at every start for every hole, called or not (about 50 to
  75 ns a hole: 1.5 ms at 32 000 holes), and once more for each object that reads them in a module's interface:
  the holes' names as facts of the object's `.pa68` section instead of a table, the question's table made from them
  and `--undefined=NAME` for the program's link (members still pulled) would make a start cost nothing a hole. It
  changes both emitters and the fixpoints' inputs (X235's second review, F9).
- [Beta 2] A directory under a library's name in a `-L` directory before the library's own, and a `-L` directory whose
  path has a colon (a run path is split there): the linker takes the library, then the linked program fails at its
  start (status 127) and the engines that load cannot load it (status 3).
- [Beta 2] A protected object of a library given to a program through C: the C compiler's copy relocation is refused
  there alone (OLD3), and an object of a library bound to itself (`-Bsymbolic`) is read there from a copy, which the
  library's own assignations do not reach. Remedy: objects of holes reached through the loader's table.
- [Beta 2] `-l` with no name is refused under `pa68c`'s name, `-lNAME` under the wrapper's (OLD6).
- [Beta 2] A library that defines the name of a later input's routine or frame (`pa_a2_r7_print`) is taken for it by the
  compiled session: a wrong failure, or a signal. Remedy: such names looked up in the session's own objects.
- [later] A hole whose C symbol only a library's dependency defines costs a link of the engines' object each (the linker
  tells the first only: about 15 ms a symbol, 3.4 s for 200 such holes, all of it an error path; X235's third review,
  F11).
- [Beta 2] Callbacks (X215): the reference engine cannot leave a C function while a callback inside it waits (a `DOWN`
  that halts, a parallel clause, a call that may wait, inside a constituent or in a callback another thread asked for),
  nor hold a jump to `fin` from a constituent inside a callback: `F-implementation` there (the compiled engines suspend
  the fiber); its reads are no waits for callbacks of other threads, and while such a callback is in a call marked
  `BLOCKING` the program stands.
- [later] Behind a jump to `fin` an event routine or a format of a module's text is `F-scope` where it needs what stands around the
  module, or the frame of a module on the stack that has no postlude, also while the module waits; a callback runs there
  (Companions M 10.5 and F 4.5).
- [Beta 2] A generation in the `FOREIGN` value's own form (beside the address C calls, which C does not see) would let
  the stub of a released durable trampoline be given out again; until then each keeps its stub for the life of the
  process (sixteen bytes; X215c).
- [Beta 2] A hole onto C as the body of a routine text is an object read at every call (`PROC f = (INT x) INT: NEST
  C "labs"` reads the bytes of `labs`): through C such an object that is a function does not link (`R_X86_64_PC32`), on
  the other engines it reads the function's code (the C type does not match: the program's own error).
- [Beta 2] A jump out of a parallel clause waits for the functions of the constituents it leaves also where nothing was
  lent; a row copied for a `BLOCKING` call is lost where a jump leaves the constituent inside the call.

### Library (the Standard Library Corpus, decided 2026-11-10)

- [Beta 2] The first complete cut (the table's Beta 2 condition), behind selective import:
  comparing texts without regard to case and the
  mappings that depend on a language, the searches for rows of other modes, sorting rows of other modes than `REAL` and
  `INT` and searching sorted rows, POSIX patterns, encodings beyond UTF-8; a mathematical library of our own, and every
  operator and standard function for the double-double types of the math modules.

### Checks, tools, documents

- [later] Measurements a platform: one tool, one file a platform, the same tables, so that platforms can be compared.
  Behind the first round of optimisations; `doc/` itself states no figure.
- [later] `pa68parse` alone refuses a program that applies a monadic operator an access clause reveals: without the
  module it reads the operator as a cast's declarer (`E-SYN-29`); a compilation, which has the module, takes it (X239's
  review, O4).
- [Beta 2] The users' documentation held to the engines: the checks run the command lines of the README,
  `doc/options.md` and the skill (`make check-skill`) and the examples of `doc/` (`make check-docs`), not what they say
  in prose; the skill
  reaches a program's command line through the GNU compatibility prelude.
- [later] The wrappers, `pa68tune` and `pa68devices` do not look at their own output: `pa68nc --help > /dev/full` ends
  with 0, where `pa68c --help` ends with 2.
- [later] A library of a link pragmat that is not found: `pa68nc` and `pa68cc` end with 1, the engines that run the
  program with 3.
- [later] `tests/tools/listing-check.py` fails under `--opt` for a program with a routine that calls `read` and is called
  nowhere.
- [Beta 2] `tests/tools/repl-check.py` given one `.in` file, and `golden-check.py` given one `.a68` file, where each
  wants a directory, run nothing and end with 0.
- [later] `vec-check.py`'s sweep of `place_loss`, a program of eight futures, wants two runs to end alike. Now and then one
  has given its dead rows back before the device is lost, and ends with the right value: each run is to be judged alone.
- [later] GCC copies a union through its `long double` member: reported as GCC's bug 129780. The second form of such a
  value (`doc/cabi.md`, "A long real inside a union") stays while a supported compiler has the defect.
- [later] The IR listing (`--ir-listing`, D109) is not offered by a session (`pa68i`), which compiles every input with
  the whole session again.
- [later] The editor package (`language-algol-68`): a first load in Pulsar or Atom. ALGOL 68 on GitHub comes with
  github-linguist/linguist#8326 (another grammar); our heuristic for the shared extension `.a68` is offered there.

## How a change lands

A change is built on a worktree of main, verified there (style, goldens, corpora, the A/B against the previous build,
the whole check, both fixpoints, generated programs, its planted defects, an independent review for the larger ones),
landed, and verified again on the repository before it is pushed. A change that lands leaves this document: its
entry goes to the top of `CHANGELOG.md`, a few sentences long; what it leaves open stays here, under its area, in one
to three lines. Measurements belong in the commit message, the history in the change log.
