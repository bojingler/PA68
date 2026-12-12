# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2026-12-12

- **X209**: the second Beta 1 review of the front end (no soundness defect; its F1 to F3 here). X205's judgments of what
  a pure routine text calls are asked once a node, with a mark while a node is in work: a chain of identities each
  choosing the one before twice cost twice as much a link (2.6 GB at twenty links), and any chain is linear now. A
  chain of more than 32 identities is no longer refused as a cycle; a cycle is one of identities that name each other,
  met in work. A call whose primary is no identifier (`(c | sq | cu) (x)`, `(sq) (x)`, `pick (FALSE) (x)`) is judged by
  what it yields, in a deterministic body as in a pure routine text, as the same call through an identity is.
  `tests/tools/lookupcost-check.py` has the chains.
- **X208** `a40d602`: an access clause that invokes a module through the head of a module it names (LB 3.6.2.b) needs, where it
  stands, the environ of that module's declaration where the declaration is handed on (of a module on the stack), as
  for the modules it names. A routine text in a module of a range whose clause invoked, through a head, a module that
  its own module takes from whoever invokes it (a module that the head of the module around revealed) was a routine of
  the module around, where that module's routine is no parameter: every engine refused the program with the lowering's
  internal fault `E-IR-7` (a generated program of seed 3021 found it; a module that no clause invokes was enough). Such
  a routine text is now of its module's invocation, as one that applies an identifier its module takes is
  (`spec/modules.md` 10): kept by a variable of the module around it is `F-scope`, where it ran before if the module
  around invoked the inner module itself. Where the module is of a packet laid out for the run nothing is handed on and
  nothing changes. The generator of module programs makes the shape, with no draw, and runs it in about a fifth of the
  programs.
- **V7b** `2a2ca3a`: the bodies of `DPAR FOR` loops run on a device that takes them. With `--vec` the native emitter writes an
  entry for every loop whose body is eligible (its captures as a chunk's record holds them, the formats, the result, the
  profile) and makes the loop's result in the shared domain of the device that places; where a device that runs bodies
  is attached, the worker that creates the loop measures its first iterations also with one worker and offers the rest
  to the layer, which launches the body where a device runs bodies exactly, every row it reads and the result lie in
  that device's domain, the model or `offload=always` says so and the scheduler finds room, and waits parked. The flag
  gives the rest back to the host, which writes over what the device wrote: values and failures stay the host's. A
  launch given up keeps every row it reads and its result until the device has ended it, and the program gets a row of
  the host's; after a lost device the host computes the whole loop again; the device's thread has a worker's stacks, and
  their ends are the flag; the end of a run waits for no launch; the layer collects only where native code collects (a
  program through C with a module compiled apart collected there before, and lost rows under the collector's stress).
  The sim runs bodies in the host form (`sim.bodies = host`); the scheduler's log names a body's launch and
  `sched-check` has its rule; the report says what became of every body. Without a device that runs bodies nothing
  measurable changes; beside one whose model gives a loop to the host, a short loop costs 59 to 140 ns more with one
  worker.
- **X207** `f88ce34`: the GNU prelude declares what GNU Algol 68 declares: `string_to_real (s, r)`, `string_to_long_real` and
  `string_to_long_long_real`, the Report's `string to L real` (RR 10.3.2.1.j) with its mode `(STRING, REF L REAL) BOOL`,
  and no `string_to_int` (GNU Algol 68 has none). The old one-parameter forms failed with `F-implementation` on the
  compiled engines and gave junk on the reference interpreter (signs ignored, a radix taken, an overflow wrapped); now
  the routine is prelude text over the conversion every reader has (the hole `text to real`), one meaning on every
  engine. The places are the Report's and GNU Algol 68's (`s[1]` the sign, `^` the times-ten character); the value is
  correctly rounded from all the digits, the exponent is applied, and a character the Report's `char dig` does not
  define makes the text no number, where GNU Algol 68's executables drop the exponent, read such a character as -1 and
  round at every digit.

## 2026-12-11

- **X205** `377fb5c`: D116 built. A pure routine may receive an unqualified routine, pass it on and yield it, but not call it:
  such a call is `E-EFF-4` (Foundation 6.2.1 item 5, through rule 3 and 5.3.4). A pass behind the effects walk judges in
  a pure routine text the routine of every call and every deproceduring, also a second one and one behind a
  dereferencing: it must be one the text cannot have received. Such are its own routine texts and identities of them
  (also chosen by a choice or a case clause, in parentheses or cast), values of a `PURE` mode, standard routines, the
  parameters of its own routines where the text gives them only such routines (a least fixpoint over "calls or hands
  on"), and the yield of a call where the routine called is a routine text of its own whose every yield is one (a least
  fixpoint over the texts): a yield is judged by the text, not by what the call gives it. What a name refers to (a
  variable, a `REF` parameter, a field or an element of a name) is not (D116's reading in X205).
  Behind an error of an earlier pass the rule says nothing. The compiler's pure routines called the routines they were
  given (46 calls): its walkers of operands yield what they found (`operand_places`, `operand_values_by`) and the pure
  callers loop themselves; the output of the compiler is the same byte for byte.
- **X203b** `1061683`: an exhausted stack in a task is the task's failure (D115), where the runtime can unwind the task safely:
  the instruction in the program's compiled code (every native object and every C text of a program registers its
  code, no function moved), the pool's lock not held, no group begun and not joined; the last 16 KiB of a stack are
  the runtime's (a poll, an `AWAIT`, a group or a loop entered with less is the end, counted on the main thread from
  where its stack truly ends). The handler unblocks SIGSEGV and gives back a call's park before it jumps; the landing
  gives the dead stack back; the failure is selected, propagated by `AWAIT` with its note and dropped unobserved as any
  failure; an input of the compiled session whose stack ends fails and the session goes on. Elsewhere the program
  ends, allocating nothing on the way. A task path is written cut at 2000 characters on every engine, and an `AWAIT`
  passed again in a row is one note with its count. `tests/stackend`, `tests/repl/stack_input`, more cases of
  `tests/native/stackend_test.c`.
- **X202** `47df5b6`: D80 across a module's boundary. A jump in a module's prelude over a declaration of the prelude is seen
  wherever the declaration is applied outside the prelude: in a clause that accesses the module (directly, or through
  the module's routines, operators and modes, a module it publicizes or a module the clause invokes behind it, and a
  call in place of a routine onto C), in the module's postlude, in a later input of a session. The run fails there
  with `F-undefined-value` on every engine, with and without the optimiser, in both forms of a module; before, the
  application read 0 (a variable: `F-nil-dereference`) and the C function was called. The compiler warns at the jump
  where the compilation sees such an application (`W-before`; a later input of a session gets none). A module on the
  stack hands such a declaration on with the mark of its elaboration, a structure of the mark and the value; a module
  compiled for linking whose interface would carry one that an accessor applies (by identification, not by its
  spelling) is `E-MOD-21`. The native emitter chooses its register homes in one pass over a routine (it scanned the
  routine for every slot, the square of the slots), and the optimiser folds a field selected from a structure display
  and a branch on a constant truth value.
- **X204** `bee9bf5`: the Beta 1 review of the front end's rules for the deterministic extensions. A routine of the standard
  environment that is not in the deterministic primitive set, applied as a value inside a deterministic body or a pure
  routine text, is judged as its call would be: `E-EFF-4` (`random`, the GNU prelude's `puts`), `E-EFF-2` where its mode
  is transput (`newline`); eligible ones (`sqrt`, `whole`) stay values. Only calls were judged: through a second name
  declared in the body, a routine of the body that calls its parameter, a routine variable, a conformity identifier, a
  field, an element, a pure routine's parameter or result, `random` and `puts` ran on the workers unchecked (the
  review: 3 to 6 different outputs in 6 runs at 128 workers). A captured variable yielded by a choice clause where a
  name is needed is `E-EFF-1` naming rule C2, also as an assignation's destination or an assigning operator's operand
  (it was `E-MODE-116`, `E-MODE-127`); a `DPAR` of
  one unit or of a series is `E-SYN-57` (Foundation 5.5).
- **X200** `887fde7`: what applying a mode as an actual declarer brings is one rule in one place, `bound_facts` and `bound_reach`
  of the modes module, beside the mode table (it needs the mode pass's identification): every bound, in every
  dimension, field and flexible row, and through the generators of its plain bounds, their declarers' bounds and
  fields, the modes named there, at any depth (RR 4.6.2.a, 5.2.3.2). The rule of the bounds that are routines of their
  own (X42, X188; `routine_bounds` of the parser before) is made there too, and the scope pass, the effects pass, the
  lowering and the interface writer read it instead of walks of their own, each of which held a part. A variable of the
  creator that such a bound assigns, reads or hands on is `E-EFF-1` (`E-PURE-1` in a pure text) at the body's own
  application, with both modes named; a value it applies is the body's capture; a routine text over it needs the
  environ it applies; a module on the stack hands on the routines of bounds reached so. Before, a unit of a `DPAR`
  that applied a mode whose plain bound generated a mode whose bound assigned a variable of the creator raced (12057
  of 20000 increments at four workers), a value read there failed to compile (`E-IR-4`), and a body elaborated a skip
  for a routine of a bound that its module did not hand on (2 for 8; `E-IR-9` now, where nothing was refused).
- **X203a** `28bf8cc`: the runtime takes a fault for the end of a stack only in the guard of the stack in use: the main thread's,
  asked of the system when the runtime starts (the gap of the kernel on either side of the end its limit gives it), a
  worker's, asked when it starts, a constituent's fiber; a fault anywhere else, a protected page just above a stack
  among them, is the system's (before, any fault up to a mebibyte above the stack pointer was the end). Where the main
  thread's stack has no limit the old test stays (Q6). The native code takes frames, task frames and stack arguments
  of more than 64 KiB page by page from the top down (`sp_down`), so a frame larger than a guard no longer stores
  below it; below the margin the text is the same. `tests/tools/stackend-check.py`, `tests/native/stackend_test.c`,
  five recursions with frames of 2 MiB in `tests/limits`.
- **X201** `52c1593`: a DPAR FOR at the outermost level of a module is right compiled apart and on the stack. The environ of a
  declaration is one rule, the scope pass's per declaration (`env_of_decl`): the control of a loop and the identifier of a
  conformity alternative belong to that construct's environ, not to the environ their declaring node stands in. Taken from
  the node, a DPAR FOR's control (a parameter of its body) counted as a definition of the module's outermost range: a packet
  compiled apart (`pa68nc -c`, `pa68cc -c`) gave it a place of the module's routine and numbered the body's slots without it
  (natively wrong yields without a word, or a fault; through C a text that did not compile; an IR fault where a slot fell
  outside the frame), and a module on the stack exported it where a bound in the body applied it (`E-IR-7`). The places of a
  packet, the ranks of its interface, the declarations of a module on the stack and the analysis of M2e read the one rule
  (`tests/sep/outer_single`, `outer_bodies`, `tests/mod/stack_dpar_for.a68`, the IR golden `tests/ir/outer_bodies_module`).
- **V7a** `26237e6`: which bodies of `DPAR FOR` loops a device can run. `DEVSUBSET` (`src/ir/devsubset.a68`) is one predicate over
  the IR the host's emitter gets: a body is eligible where every instruction is of a subset (the arithmetic,
  comparisons and conversions of integers of 8 to 64 bits, bits, truth values, characters, `REAL` and `SHORT REAL` that
  a device does to the host's bits; captured rows read by subscripts; the body's own variables; the constants of the
  standard environment), named kind by kind so that a new kind is ineligible until it is named, and what a body reads of
  its own frame or variables is written before on every path (a forward analysis). The verdict gives the
  first reason a body is not eligible, the formats it needs, its checks, its captures as the record of a chunk holds
  them and the profile of one pass through it; `pa68ir --vec-bodies` prints it (`--check=LIST` for the checks), and
  the table of sites is of format 3 where a body is among a unit's consumers (its verdict and profile), which the
  runtime reads as format 2: no body runs on a device yet, and no program's text changes beside such a table.
  `tests/vec/bodies.a68` has a body for every row a legal program reaches, in and out, and `devtext-check.py` holds the
  verdicts to its expectations and to a predicate of its own over the dump of every test with such loops.
- **X198** `8bb4a65`: a jump to `stop` or `fin` inside a deterministic body (a unit of a `DPAR`, the body of a `DPAR FOR`, the
  clause of an `ASYNC`) or a pure routine text is `E-CAP-3`, as a jump to any label declared outside the body is
  (Foundation 5.3.1, rule C4; D114). The effects pass took the labels of the standard environment for standard
  facilities bound statically and let such jumps through; the compiled engines then ran them on whatever thread ran
  the task (a worker jumped to the main thread's jump buffer: crashes and garbage at the end, the review of X196
  saw 22 runs in 40, and a stop by a worker won over an earlier unit's failure). A future nobody awaits whose body
  fails changes nothing the program can see (`tests/run/unawaited_failure.a68`, at 1, 4 and 128 workers).
- **X199** `6348cf0`: the CUDA Toolkit as a judge, never at run time (D113). `make check-cuda-tools` (in the whole check; "not
  tried" without the toolkit): the runtime's PTX (`tests/native/ptxkernels.c dump`) names a rounding for every
  floating-point operation and holds no `.ftz` or approximation, and `ptxas` takes it for seven architectures and
  writes the same machine code with contraction allowed as without (`tests/tools/ptx-check.py`); our declarations of the
  driver's entries and our numbers of its interface are held against `cuda.h`, every exported name under its own
  declaration (`tests/tools/cudah-check.py`, 76 assertions; the backend's two options of `cuModuleLoadDataEx` are named
  now). `make check-vec-device` adds `compute-sanitizer`: every kernel launched as the backend launches it over buffers
  of exactly its elements under memcheck (249 launches), the trees under racecheck and synccheck
  (`tests/tools/sanitizer-check.py`), and every device configuration's programs under memcheck
  (`vecdriver-check.py --sanitizer`, 128 runs): no error. Each check finds its planted defects (a `.rn` dropped from a
  multiply-add, a parameter of another type, a number changed, a read one element beyond a buffer, a barrier taken out).
  `nsys` measured what a host's fault on managed memory the device holds costs: about 25 µs and a granule of 64 KiB a
  fault alone (`doc/vec.md`).

## 2026-12-07

- **X196** `0600a23`: the scheduler's log is whole

## 2026-12-06

- **X197** `1534ea4`: vecsites-check removes its scratch directory
- **X194** `d7c4dc1`: the library recognised by the files its units were read from
- **X195** `5598557`: the verbose VEC report reads its two counts at one moment
- **X193** `4077538`: pa68crun removes the program's object as well
- **X192** `dcce9f6`: the README gives an overview of the documentation
- **0.5.0** `e5add36`: 0.5.0: release 0.5.0
- **X177g** `9549565`: the scheduler and co-execution judged on the CUDA device
- **X191** `0e074da`: septime-check's grid through C moves a function by its step
- **X190** `23c6099`: the roadmap's release and VEC items say what is open
- **X177f** `90090d8`: one computation divided between a device and the host
- **X150** `2dce535`: the sizes establish gives bound the book; the Report's check pos
- **X188g** `94e6942`: the reference interpreter's calls have a depth
- **X188f** `191368a`: a bound that applies its own mode again is a routine of its own
- **X188e** `ce60d71`: the bounds of a declarer are collected however deep its modes go
- **X188d** `fb3cdde`: a mode is spelled in 2000 characters at most
- **X188c** `0bfef90`: the lowering lowers nothing behind an error of the front end
- **X188b** `1e6a6c3`: a specified unit in a conformity clause's out part is E-SYN-56
- **X188a** `ec46178`: the skeleton stays in the tokens, a refused definition told once

## 2026-12-05

- **X189** `4e8155d`: the README points to the documents; the skill learns VEC
- **X187** `3467cba`: ROUND and ENTIER of a real at the ends, the same on every engine
- **X186c** `632e522`: D80 follows a declaration applied through the declarer of a mode
- **X186b** `7a31b12`: the in part of a case clause is two units or more
- **X186a** `fd4c453`: a definition written with := ends the skeleton no more
- **X177d** `6140a80`: computations beyond the budget cut into pieces, a part kept
- **X185** `ff59a30`: the timing checks judged by the ratio of one round
- **X184c** `faa90f6`: the end of a session revokes the modules it elaborated
- **X184b** `1b3f017`: an access clause input is shown; inputs read as compiled
- **X184a** `02ec8a3`: an input that does not run to its end stays as a dropped unit
- **X176e** `ce04207`: CUDA gives the scheduler no where and no advise
- **X177b, X177c**: the scheduler of shared memory for one device (V11; `doc/vec.md`, "The scheduler of shared memory").
  The sim models what it decides against (its own memory, the moves' costs, two engines, advice, where granules lie), and
  the backend interface gets `where` and `advise`. `rt/c/pa68vec_sched.c` places each block of a vector generator by its
  table of sites or its history, plans every computation a device is given (where the device is full, a collection
  first where the domain has taken since the last one at least what the plan lacks, else evictions by least recent use;
  prefetches, pins; the layer's trigger 2 asks for a collection by the same rule), and brings results and rows the host
  uses next home by prefetches (the return rule learns from the host's faults which granules it takes); a freed block
  gives back the granules of all the storage it owns (`pa68_gc_block_storage`). Its tables (units in a treap, per granule
  the belief, the pins, the live units, the last move and the advice in force, per device the lists of candidates by
  last use and the dead granules) keep a plan to what the computation names: its work, counted, grows with the logarithm
  of what it holds (`tests/tools/schedscale-check.py`). A read copy is believed only where read-mostly advice is in
  force, and every unit with a granule on the device is a candidate or in use. `PA68_VEC_VERBOSE=2` logs every
  decision with the sim's own answers, and `tests/tools/sched-check.py` makes each again by the rules; losses swept at
  every move and launch give the same outcome by the belief as by the exact sim (`tests/vec/plans`).

## 2026-12-04

- **X183d** `7aaf555`: the stage-1 interpreter wraps a product to 64 bits by the rule
- **X183c** `3a9bc4f`: an operation takes the checks of the input its text stands in
- **X183b** `9951da0`: a LONG REAL divided by zero is a division by zero natively
- **X183a** `3939399`: a failing assigning operator leaves its name as it was
- **X182** `ff64dec`: listcost-check's time by the median of a round's ratio
- **X181** `5743985`: SHORTEN of an integer beyond the shorter size on every engine
- **X180** `4e5f73b`: lookupcost-check in rounds, medians of differences
- **X179d** `19b05d4`: the lexer's reserved words by length and first letter
- **X179c** `81630ab`: a hole's facts in its word, arguments in local rows
- **X179b** `522531a`: the interpreter's registers by number, one subscript by itself
- **X179a** `09ecb55`: the mode table handed on by its name
- **X176c** `4bf422a`: the host's rates for the cost model (pa68devices --measure host)
- **X176b** `2962267`: the CUDA backend of the layer of devices (V6 of 0.5.0)
- **X176a** `8ea1006`: the OpenCL backend of the layer of devices (V5 of 0.5.0)
- **X177a** `6506ceb`: the table of sites in its full form (VECSITES)
- **X178c** `b9f8c05`: abandon_cancel's pool check made certain by its shape
- **X178b** `f1778fe`: simdcost and readycost where the tool runs, in rounds
- **X178a** `45422bd`: the timing judge of separate compilation moves all the code
- **X175a** `da101a2`: the IR listing, pa68c --ir-listing=FILE and pa68ir --source
- **X174** `00a20c0`: the interpreter and the session PA/68 builds ship

## 2026-12-01

- **0.4.0** `470c54f`: 0.4.0: release 0.4.0
- **X172d** `6061d73`: the offer of whole-row work to the layer's devices
- **X171c** `759769c`: REAL homes in vector registers, the real division in place
- **X170d** `a4cb7cf`: the C at -O2, and the blanks of a new row
- **X172c** `7682f9f`: the switches --vec and --vec-memory, the review's repairs
- **X172b** `fc35b57`: the allocation of vector generators and the table of sites
- **X172a** `1f007f4`: the collector's domains
- **X173a** `8d1e05b`: the parser's indicant lookups by a chain per symbol and range
- **X173b** `8406f5f`: the coercer's carriers by a chain per balance
- **X173c** `2ca600f`: the mode pass's lookups by index
- **X173d** `f7893ed`: the interning of modes by chains
- **X173e** `a6b86f4`: the identification's stack by a chain per symbol
- **X173f** `017e5ee`: the mode pass's find_declared by a chain per symbol and range
- **X173g** `d4c92f0`: the skeleton's E-SYN-39 check by a chain per symbol and range
- **X171a** `4570b1e`: maps packed by the native emitter (SSE2, AVX2, AVX-512)

## 2026-11-30

- **X170c** `dc7924d`: the runtime's vector kernels
- **X170b** `1722638`: the processor level of a build (D105)
- **X170a** `9834b8b`: the processor's vector level in the platform record

## 2026-11-29

- **0.3.0** `559bf27`: 0.3.0: release 0.3.0
- **M3c** `5b30060`: a packet compiled for linking, its interface, and its accessors
- **M3b** `52e121f`: frames of the program and of modules by name
- **M3a** `81d8fdc`: the constituents of a union in an order of their structure
- **X168** `1e0f3a3`: sizes beyond the platform's refused, --fold-sizes folds them
- **X169** `bb5da45`: D80 behind a jump, through the texts applied behind its label
- **X165** `da4791b`: the library module that publicizes an undeclared name
- **X167** `8479d0a`: D80 at the calls of modules as Lindsey and Boom take them
- **X166** `07123f0`: the operators of the Report's standard prelude that PA/68 lacked
- **X164** `62c5ff4`: a session takes inputs of comments alone
- **X159** `46eaa18`: the chunks of a loop are split again
- **X158** `439aed4`: futures that nothing can reach are dropped or stopped
- **X160** `cd31c63`: runs given up, and the stress mode's collections

## 2026-11-28

- **X157** `b4b0eaf`: what the catalogue of the codes found; D95
- **X162** `6c90402`: an unknown pragmat is told (W-pragmat, D96)
- **X161** `4abe7dc`: the primary of a call before its parameters (D94)
- **X156** `41805f3`: VEC as HEAP (D87 to D90)
- **X163** `075b06b`: POINT stropping for every tool (--point, D97)
- **X155** `892d6d9`: the Report profile, --report for every tool
- **Public** `5c84061`: CONTRIBUTING.md, and the repository public
- **0.2.0** `8d2b8c8`: 0.2.0: release 0.2.0
- **X153** `3a92bce`: foreign lowering, D83 made true, D80 for modules and modes

## 2026-11-27

- **M2e** `b1a1daa`: modules on the stack and bodies in the lowering
- **X151** `969010a`: the files of the system layer: the reader, named pipes, fopen
- **X154** `4cfc5f1`: a future that SKIP or a generator gives is a completed one
- **V12** `ccdb82e`: the generators of the checks
- **X152** `9858e3f`: a conformance statement, true of main
- **X149** `0057949`: an input of a session that is an expression shows its warnings
- **X148** `24a589a`: integers read at the ends of every size
- **X147** `67e2891`: the work behind Alpha is 0.2.0-dev
- **X146** `decffd0`: a write beyond the size limit of a file is a refusal
- **X145** `a9371ef`: flush, a routine that writes out what a file holds (D77)
- **Alpha** `1183acb`: release 0.1.0
- **X140** `b18e7c3`: an application before its declaration fails at the application

## 2026-11-23

- **X144** `fb722d9`: a union written with one constituent is E-MODE-103
- **X143** `938deec`: the run wrappers hand the words behind the file to the program
- **X142** `d226fb3`: the checks set by a pragmat (O-4.1)
- **X141** `46f4ebe`: the names of --check that switch nothing go (D78)
- **V11** `16885c7`: the check's first half shortened
- **X139** `e0bafcc`: what a C function writes into a value is lost on every engine
- **X138** `d51d62c`: a jump into a module's prelude when it is done is F-scope
- **X137** `a99c0f3`: a clean nightly: the GNU profile without makers of routines
- **X136** `a4e310b`: bold words of other kinds hide a module; STANDARD is no module

## 2026-11-22

- **X135** `6f4c14a`: make install, and wrappers that find their files where they are
- **X134** `3653598`: the standard environment has a switch of its own (D79)
- **X132** `48ec11c`: a format kept by a file whose environ has ended fails at the call
- **X131** `4754110`: values read under pictures put together in a row
- **X127** `a783690`: a picture without a routine staticized once for its format
- **X130** `195c3d3`: a picture is taken before it is staticized (RR 10.3.5.b)
- **X133** `8b0460b`: a published skill for writing ALGOL 68 with PA/68, and its check
- **X128** `b4cf2e8`: rows inside rows deflexed all the way (RR 4.7.1)
- **X129** `8fc7137`: one place in a frame for values never needed at once
- **X126** `8ba0eae`: the formatted transput hands the record of its file on
- **X125** `d129e94`: get looks the record of its file up once and hands it on
- **X124** `18f9297`: a FILE value copies its terminator and its event routines
- **X123** `eb6f076`: an event routine whose environ has ended fails at its call

## 2026-11-21

- **X122** `1622dcb`: the record of a file is looked up once and handed on
- **X121** `fdcc4f2`: a program whose output cannot be written receives the error
- **X120** `d2b2fa0`: the digits of an integer by INT divisions within 2^31 - 1
- **X119** `95b9d09`: a variable in a foreign bound is told for the right body
- **X118** `b846f3f`: the generator of publicized modules writes misplaced PUB
- **X117** `fcc73eb`: a control character in the name of a file is escaped in C text
- **X116** `51901fb`: PUB where nothing is publicized is E-MOD-7
- **X115** `b9fe443`: the compiled session reads its lines through the runtime it hosts
- **X114** `a84c439`: a file that tells no size is read to its end, a directory refused
- **X112** `9f7b5dd`: the scope of a united value without a call where it holds names
- **X111** `3645a74`: a tool that cannot write its standard output says so
- **X109** `5765e8d`: SKIP of a structure with a character field is a blank there
- **X108** `68efd56`: three dump tools that died on programs of the tests
- **X107** `abaa860`: the C path computes the short reals in binary64
- **X106** `7e2638b`: what step and hole do rarely, in routines of their own
- **X105** `47f096d`: the interpreter's value holds a 128-bit word by its name
- **X104** `32cfee9`: the reference interpreter keeps denotations and canonical modes

## 2026-11-20

- **X103** `20da0fc`: pa68restyle writes a source whole or not at all
- **X95** `1aa39c2`: a native prologue clears cells of sixteen bytes: stores, a loop, words for cells that stand alone, a string store from four kilobytes
- **X100** `4a16811`: a C function sees zeros in the bytes of its arguments that are no value
- **X97** `fc36949`: the collector's memory is the system's zero pages, left alone
- **X101** `1c8bc2e`: an alternative of the interpreter's hole is a routine of its own
- **X99** `e1b6e75`: a compilation asks the system for half of what it asked

## 2026-11-19

- **X98** `41e62c3`: the tools of the bootstrap stage read a text in one block
- **X96** `9d6bb99`: a program's start costs a third; the core holds what it exports
- **X89** `0a13962`: a scan and a sort work in rows of their own below their tasks

## 2026-11-18

- **X86** `e67afbf`: rows that cannot be had are refused; empty rows have any bounds
- **X90** `759746f`: a routine put in place keeps what it was given; copies for calls
- **X94** `dbbc05d`: the wrappers read their own switches as the tools do
- **X93** `e3d6c74`: every tool refuses an unknown switch and answers --help
- **X92** `1f1eb7a`: an overview of the switches of the compiler and its tools
- **X91** `6c3b735`: a tool of the bootstrap stage gives itself the stack it needs
- **V10** `a8c2d3c`: the module generator leaves out a model deeper than Python goes
- **X84** `238c1ac`: a routine known where a deterministic body or a routine takes it
- **X85** `4c9b07f`: a reduction's tree is elaborated by a loop, a sum's tasks larger
- **X88** `917eff4`: the runtime's objects are made again when their flags change
- **X87** `cff3ca0`: the runtime clears the upper halves of the vector registers

## 2026-11-17

- **X83** `7f5ee76`: a row given to a known pure routine that reads it in place is lent
- **X82** `d9f63dc`: a row that a parallel loop only subscripts is lent to it
- **X81** `44f21b0`: local rows of plain elements lie where no collection reads
- **X80** `59e2121`: the collector passes over a block whose elements hold no pointer
- **V9** `7c804da`: the checks run side by side: transcripts, generators, two halves
- **X79** `0abb00b`: names in the emitted texts are quoted rightly, and written once
- **X78** `e6ae2a8`: the text of a program has bodies only for the routines it needs
- **X77** `759ad44`: formatless input reads in runs, and a stream holds one line
- **X76** `e2979db`: the finished lines of an output that is no terminal wait for a block
- **F6b-3** `7f7e809`: a compiled program's read of the standard input is a wait like a call that may wait
- **F6b-2** `fd24605`: a constituent inside a call that may wait does not hold the other constituents
- **V8** `8e22d55`: a recursion too deep for the model is a program beyond the budget
- **X75** `5e98bea`: the reference interpreter brings back to C only the objects the program has changed
- **X74** `c1c6a63`: a module of the standard environment is given to the tool, never found by its name
- **F6b-1** `2e0a90c`: the hole mark BLOCKING: a collection does not wait for the call
- **F6a** `06b0d36`: the hole mark PURE
- **X73** `a1de450`: a field of a field of an element of a row value is read where it lies
- **V7** `621f172`: the review's generator of publicized modules joins mod-gen.py
- **X72** `1b754ab`: for the bold words a loop is a range from its first symbol
- **X71** `c5d2005`: a module definition without an indication ends no tool

## 2026-11-16

- **M2d-2** `c205857`: a module publicizes modules
- **V6** `af6daf3`: generated programs with modules are a check, against a model
- **X70** `f067a9c`: a nonlocal jump gives back the data stack of the routines it leaves
- **X69** `09697dc`: a formal hole the parser found no name for ends no tool
- **M2d-1** `510085d`: a module is declared in any range
- **X68** `2b49481`: only what a routine has in hand across a jump is volatile
- **M2c-2** `4ab91ef`: an access clause invokes wherever it stands
- **X67** `d99f91f`: the C backend keeps what a routine has in hand across a jump into it
- **MC35** `3cfce13`: the ghost element of a flexible row
- **MC34** `3658ae3`: the environ of parameters, operands and bounds; a yield is judged as it is yielded

## 2026-11-15

- **MC33** `41befa5`: a name of a flexible row is rowed, and the name built is transient
- **MC32** `9c84492`: a transient name is not kept
- **X66** `99cc751`: a routine gives its file another format while one is being read
- **X65** `91e561d`: the text of a format is checked when the program is compiled
- **X64** `c58a993`: four formats that were read wrongly, or for ever
- **X63** `92d0661`: a value under a picture makes no storage of its own
- **X62** `9f56335`: characters are written in runs
- **X61** `c50f1fb`: the record of a file stays where it is
- **X60** `2b14fd7`: fixed and float write their text once
- **X59** `0be7775`: the conversions between reals and their texts work in place

## 2026-11-14

- **MC31** `75f51b3`: a real written under an exponent frame has the digits of its value
- **MC30** `2039fa8`: a real that is read is the correctly rounded value of its format
- **MC29** `998ac5b`: a file on the stand back channel is linked with a book
- **MC28** `25e1fc4`: the current line of an output stream: backspace and set char number
- **M2c-1** `bd61c21`: modules are invoked and revoked by access clauses
- **X56** `bd61c21`: the JIT engine runs a program given as a file as one attempt with its preludes
- **X57** `3f9f6dd`: a task that stops the program
- **X58** `0209f2b`: a jump without a label ended the front end
- **The MC Test Set** `0a1ddd3`: the documents refer to it through algol68.org
- **M2a2** `2eded54`: Companion M, Draft 3
- **X54** `dff5dd2`: a routine over what a body holds has the body's scope, in a module too
- **X55** `961d5ae`: the lines of a session's earlier inputs

## 2026-11-04 to 2026-11-13

- **The MC Test Set** (MC0 to MC27): a check of what each of its 190 programs must come to on every engine, and the
  Report's rules its programs found broken, with the owner's decisions on what it left open.
- **Modules** (M2a, M2b): Companion M, Draft 2: Lindsey and Boom's facility, modules seen through access clauses.
- **The foreign interface** (F1 to F5, X52, X53, V4): C functions through formal holes on every engine, libraries,
  names and rows lent, structures, `FOREIGN`, C objects; generated calls as a check.
- **The library** (SL1 to SL4): `KERNELS`, `TEXTS`, `CHARS` for all of Unicode, `ENCODINGS`, `CTEXTS`.
- **Formats** (X48 to X50): `FORMAT` variables, dynamic replicators, the scope of a format's routines.
- **Pure routine texts and bounds** (X35, X40, X42, X44): the frozen environment, closures that are never values,
  bounds that declare as routines of their own.
- **Limits and the checks** (V1 to V3, V5, X38, X39, X43): tools that recurse or take memory without end are stopped,
  the checks run side by side and write nothing into the tree, a stack or heap that runs out is a failure.
- **Scopes and environs by the Report** (X29 to X34, X36, X37), **modules by name and the platform record** (X22 to
  X24), **soundness of the deterministic extensions** (X26 to X28), **corrections** (X41, X45 to X47, X51).
- **What the parallel runtime costs** (X12 to X21): a queue per worker, cancellation, measured chunks, the long copy,
  bare frames.
- **Conformance and the style review** (C2, CW, `BYTES`, X11, ST0 to ST5): captured variables as values,
  `W-conformity`, `L BYTES`, the sources against the house style; the editor package `language-algol-68`.
- **Milestones** (2026-11-04 to 09): A (the reference interpreter), the self-hosting fixpoint, B (the Report's
  transput), C (the native backend with DWARF and the collector), D (diagnostics, floating point, purity), R (the
  parallel runtime), X (the optimiser, register homes, the JIT), L (the native ladder, elementary functions), V (the
  validation matrix). The entries as they stood before the change log was split from the roadmap are in `ROADMAP.md`
  at commit `708bb61`.
