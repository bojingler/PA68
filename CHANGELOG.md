# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2027-01-02

- **X316**: the routine that a C function had kept still ran, in a later input of a compiled session, over the variables of one that had
  failed, where the function had returned and its task had not gone on yet. Its call ends then whoever is left, and whoever calls meanwhile
  gets the diagnostic of an ended call, on every engine.
- **V11d** (tests alone): the check of forks within callbacks verified its stand-in of a device anew in each of its runs, and ran out of time on a loaded machine; it does so once.
- **X315** `7e0c563`: `pa68i` and `pa68devices` asked for the newest C library of the system that a build is made on (glibc 2.43), for a square root of
  binary32. They run with glibc 2.39 again, as 0.5.0 does, and `make check-install` refuses whatever asks for a newer one.
- **X297h** (tests alone): a test of a jump past two calls that are out told two things by clocks, and hung on the load; flags tell them now.
- **X297g** `e16f18b`: the reference engine follows the same rule behind a jump to `fin`. A callback that the jump left lost what it had written through
  a name of C's, and the engine used that storage later, when it was the thread's again. An event routine, a format or a durable callback that a
  packet's module had kept in its prelude was `F-scope` there when the program came to it.
- **X297f** `29cd4f1`: in a compiled session a callback that came to a failure, a stop or an ended environ between two inputs ended the session, and
  one that an input had left halted failed when it went on. Behind a jump to `fin` the text decides now that a routine stands in which C
  calls: the program's yield the pending value, also to functions of constituents, for which a postlude could wait for ever; those of a
  module that is not revoked yet run. A turn between the constituents of a parallel clause takes no locked instruction any more.
- **X297e** `1d53fa5`: the rules on callbacks that no test held have one: a stop in a callback of a C library's thread, also in a session, a call
  through a handle released long ago, the end of the storage for trampolines, the modes C cannot call, and the two intrinsics under `--gnu` and
  in pure texts. Companion F says which callbacks yield the pending value while an outcome waits.
- **X297d** `6db31db`: the reference engine serves callbacks from threads of a C library while a constituent of a parallel clause computes, ends the
  program at a `stop` or a jump to `fin` in one, on whatever thread it is called, and waits with a jump until the function has returned that
  it leaves. It stood still at the first, went on behind the second, and did not wait where a callback came meanwhile. Threads that call
  without a pause no longer keep the program from its turn there either, and what a callback writes into a file is there when C goes on.
- **X297c** `a53b263`: the child of a fork stood still in a call marked `BLOCKING` where its parent had made such calls beside each other, and
  where it needed one that was out in the parent. It makes its own threads now, or ends with status 70.
- **X297b** `ab8d7f1`: a callback of a C library that was under way while the environ of its routine ended fails with `F-scope` where its text would
  go on, and neither a constituent of it nor a routine that it gave to a call begins. They went on over a frame that was gone, or wrote
  into the row of the next block. Where a C function had returned before a callback of its call had ended, the callback is the diagnostic
  of an ended trampoline.
- **X297a** `23e6be2`: callbacks from threads of a C library beside parallel clauses. A program stood still, or read memory that was gone, where such
  a callback had a clause of its own, where a jump left a constituent whose function waited for such a thread, or where one was served at
  a join and another constituent went on behind it. One rule says now who runs, and one what a jump, a failure and a stop wait for. Threads
  that call without a pause do not keep the program from its turn. What they ask of a call that is left, or of the program behind a
  jump to `fin`, gets the pending value.
- **V11c** (checks alone): the test of a loop's second computation, and the check of `verify`, cost time on a loaded machine and not their verdict.
- **V8c1** `6822190`: loops with `**` and an integral exponent run on devices: integers of every size, `REAL` and `SHORT REAL`. A device multiplies as
  the host does, product by product, so every bit is the host's; what fails there is computed again by the host. `x ** 2` and
  `x ** (- 1)` of a `SHORT REAL` need no binary64.
- **X310** `6256ae7`: with `--opt`, a loop that has a routine of a module compiled apart put in place could go on with a wrong value on a device where
  the processor fails: the module had been compiled with the overflow or the real check, the program without. The text for a device has the
  checks of all its operations now. A program and its modules compiled under the same checks never had the fault, nor a program without `--opt`.
- **X301** `0555521`: a device is verified for every operation that a loop's body may hold, by loops that the compiler writes: before, most
  of them were taken to be exact. A device that does an operation of integers wrongly is not used, one that does so with
  `REAL` or `SHORT REAL` has no loops with these; `pa68devices --verify` names the operation, the operands and both results.
  The first use of a device takes longer for it, by what its driver needs to compile twenty texts.

## 2027-01-01

- **X298b**, found by the review of X298: a loop whose text OpenCL's driver builds no longer waits for good for a kernel that another
  task queued just before. A device goes on with every launch, copy and move, so that many short ones never look like a device that
  stands still; moves home that never end cost the limit once, not at every computation. What refused launches hold has a bound, and is
  given back also on a device that is never idle. With `verify`, a session no longer stands still where an input ends in the middle of
  a loop that is computed again, on a device whose driver has told that a kernel ended its context.

## 2026-12-28

- **X309** `73bbf10`: three more faults of the elementary functions, each for few operands, in every release since 0.1.0. `long exp` of the 1024 values next to -2^-65 and `long cos` of the 512
  next to 2^-32, either sign, were 1 where the value before 1 is right. `1 - 2^-53`, the `REAL` next below 1, to a power between 4.6e18 and 6.7e18 in amount was 0 or an overflow
  where an ordinary number is right. -1 to a power beyond 4.6e18, which is 1, was 0 or an overflow, for a `SHORT REAL` too. `long ln`, `long log` and `long arctan` of very large
  arguments are fast now.
- **X306** `3908fab`: elementary functions that were wrong for ordinary operands are correctly rounded now. By one unit in the last
  place: `arccos` of a `REAL` for 12 in 100 operands, `arcsin` above 1/2 in amount for 9 in 100, `arctan` and `tan` of about
  1e-8 for 18 in 100. By far more: `long ln` and `long log` close to 1, up to 1020 units; `long sin`, `long cos` and
  `long tan` close to a multiple of pi / 2 from about 130 000 on, where only 11 of the 19 digits could be right. `long arccos`
  no longer takes the slow path for every argument. A new check holds every function's value, before it is rounded, to the
  bound that the rounding test trusts. In every release since 0.1.0.
- **X303** `454e118`: a power of two reals that lies exactly in the middle between two neighbouring values, as `208067.0 ** 3.0` does, could be wrong in
  its last bit, in every size. So could `ARG` be for results below the normal range, and that of a `SHORT COMPL`, which was rounded
  twice; the interpreter rounded every function of a `SHORT REAL` twice. Results change there alone, by one unit in the last place. An exact
  power that took a millisecond takes some microseconds.
- **X285e** `7b7c1c3`: a check of devices that is asked for configurations by a name that none has ends with an error; it ran nothing and passed.
- **X308** `ec5ad4f`: through OpenCL an NVIDIA card was given up for the rest of a run now and then, in some three of a hundred runs with many
  short operations and loops, though nothing had failed: the driver had still called a command "submitted" behind which another had
  ended. No value was wrong; the processor did the work. In 0.5.0 too. And each line of a program's report of devices is
  written whole, so that a forked child's and its parent's lines no longer mix.
- **X298** `ec6bbb9`: a program no longer stands still behind a computation that the driver refused when its kernel was queued already, and
  whose kernel then never ends. Nobody waited for that kernel, and so nobody bounded it; the device is set aside now, and the
  processor goes on. No task waits any more for a device without a limit, but inside a call of the driver's that never returns.
- **V10** `2e6ae26`: the documents of `VEC` read as a whole and against the code. New is `doc/vec/report.md`: every word that a program's
  report has for what became of an operation, of a loop or of a row, with what a user can do about it; `make check-codes`
  holds it to the runtime. Stale sentences are corrected, among them who attaches devices at all, and which of several computes an
  operation of the library. The report says "the host's memory" for "domain 1". The nightly matrix runs its generated programs on
  every configuration, the tests of loops with loops that look cheap and dear, and loops on two devices of which one call of a
  driver goes wrong, each in turn.
- **X285** `81c88ec`: the companion on vector generators and devices is a revision candidate: held against the engines sentence by
  sentence, with what binds and what may change. A device does nothing until it is verified, square roots, the rounding to
  `SHORT REAL` and a product and a sum of `SHORT REAL` included. A capability that a person gives only takes away, and goes
  on doing so when the facts are found anew. A loss is met whichever call of the driver tells of it, and a run no longer
  ends well where a device was lost with which it shared memory. The report names the devices beyond the eighth, which are
  not used.
- **X305** `9670bd9`: the manifest gets back references and terms that its new form had lost, and says plainly that `1 ** x` and
  `x ** 0` are 1 even where x is a NaN; a test holds that at every size.
- **X283d**, for programs that use the library: names of its modules are changed before they are frozen. CHARS:
  `upper` is `upper_text`, `lower` is `lower_text`; CTEXTS: `text_at` is `c_text_at`, `bytes_at` is `c_bytes_at`,
  `text_in` is `c_text_in`; ENCODINGS: `ill_formed_at` is `ill_formed_utf8_at`, `utf8_characters` is
  `count_utf8_characters`; PARALLEL: `int_max` is `int_larger`, `int_min` is `int_smaller`, `real_max` is
  `real_larger`, `real_min` is `real_smaller`, `prefix_sums` is `prefix_sums_real`; RANDOM: `value_of` is
  `random_value`. `parallel_leaf` of `PARALLEL` is no longer public.
- **X302** `341747e`: while a callback of a C library's thread may come, a row variable that only its own block assigns to is no longer copied for
  every parallel loop and pure routine that reads it. So `VEC` variables are computed on a device then as well.
- **X299** `6131e69`: a routine of the standard environment is one action for the calls that a C library's threads make: `print`, `open` or
  `associate` is never interrupted by one. Two files opened by the program and by such a call could get one place in the table of files.
- **X296** `bb03ea8`: a program no longer stands still where it releases a durable callback while a thread's call of it is on its way, and then
  waits for that thread in a call marked `BLOCKING`. Until such a call is over, rows are copied and no deadlock is told.
- **X283a**: the compiler warns where a name of the library hides one of the program's own (`W-hidden`): a declaration outside the access
  clause, or one of a module accessed around it, whose place the library's takes without a word where the modes fit. For
  identifiers, modes and operators, once for each clause and name.
- **X283b**: the names that the modules of the library publicize are frozen with their modes (`tests/library.frozen`), as the
  diagnostic codes are. `make check-library` asks the compiler what each module publicizes: a name that goes, changes its
  mode, stands in two modules or has no line is refused.
- **X283c**: what the promise of Beta 1 says of those names, in the conformance statement and the roadmap; selective import is a
  condition of Beta 2, before the library grows. The documents advise to declare one's own names inside the access clause.
- **V11b** `d6fdd4b`: with the word `verify` in the list of devices (`PA68_VEC=cuda,verify`) the processor does again whatever a device has done,
  and compares every bit before the program has the result. Where they differ the program takes the processor's result and the device is
  not used again. A line tells each difference, and the last line of the run how many computations were compared, also where there were none.
- **X289** `6894410`: a program with devices attached may fork. The child ends (with a simulated device it waited for good) and computes with the
  processor alone. It has no row that lay in a device's shared memory, and ends with a message where it touches one. Until now the
  simulated device's rows were shared with the parent, so that each saw what the other wrote.
- **X285c** `cff7330`: `pa68i` attaches devices with `--native` alone. An interpreting session, and even `pa68i --help`, opened the driver's
  library that `PA68_VEC` names and had its device verified, though it computes nothing there.
- **X285b** `a7b72d1`: `FED` and `POSTLUDE` declared as a mode indication, an operator or a priority are `E-MOD-1`, as the other words of the
  module facility are. They were `E-SYN-14` or `E-SYN-15`, and `DEF` and `FED` had messages about brackets beside them.
- **X294** `6a96a72`: a program no longer stands still where two calls from threads of a C library wait for their tasks while a collection is due:
  the main thread, which serves both and went round between them, stops for it.
- **X293** `60695c8`: a routine of the program that a thread of a C library calls runs at a poll of the main thread, and may write any variable.
  Two places did not reckon with that. The bodies of a `DPAR FOR`, or a pure routine, could read a row that was written meanwhile
  where they had been given its value; and with `--opt`, natively, an identity of a structure could change. Both hold the value now.
- **X292** `13d1216`: a compiled session goes on behind an input that forks. The child removed the directory of the session's objects at its
  end, and no later input could be built; a child that reads on has a directory of its own now.
- **X291** `e3c5d16`: a line of `check-vec` failed now and then on a busy machine: it named the first of two devices as the one that fails, and
  which of them has the first kernel is a matter of who comes first. It asks now that one fails and the other has the loops.
- **X290** `4eb80f8`: a line of `check-ffi` failed once in some forty runs since X273: it counts the threads that use the collector's storage,
  and did not count the one that hands out the rest of a loop.
- **X280g** `3fa4a1a`: messages and titles that were not true for every place they speak of. `E-MODE-149` no longer says where alone
  `VOID` is written, and tells how a routine without parameters is written only for the one parameter of a routine that is no
  operator; `E-ID-4` says of no declaration of the standard environment that it hides a label. Nine titles in the list of codes
  cover every place that tells the code now. And `--check=`, `--cpu=` and `--tune=` with an empty value are refused, as
  `PR check PR` is, and so is a list of checks or items with an empty name.
- **V8h6** `8d67d56`: a loop that a session's input leaves in the middle no longer counts as one that the host computes, which made every
  later choice see a busier host than there is.
- **X288** `b725bf9`: a check tool that its time limit ends takes the programs it has started with it. They ran on alone, one for twelve
  hours, and loaded what was measured beside them.
- **X287** `754d02d`: a test of two constituents that read one named pipe no longer stands still where the system gives small pipes, and it
  tells the fault it is for in nearly every run. The document on streams says that a write which waits holds the other constituents.
- **X286** `3ee1520`: the number of a loop's chunks is stored atomically, since a worker that would split its chunk looks at it without the
  lock. The pool's native test under gcc's thread sanitizer no longer reports it; the machine code of the hot paths is the same.
- **V8h5** `c5b583c`: what a loop's turns took is their mean, so a place that is dear every second or third turn is judged by its average; a
  turn whose iterations all came back counts whole; and a place is tried again also where the loop's text has to be built for
  it first. The log says when a turn ended and why the next result lies where it does.
- **V8h4** `5f59067`: dividing a loop among devices is one side of the choice of its place. The parts are cut by what each device has
  taken in truth, and every part of a turn teaches its device.
- **V8h3** `82e3f22`: a loop's text is built for a device when the build is paid for by what the loop has lost without it. A program of a
  few short turns no longer spends its time in the driver's compiler.
- **V8h2b** `b1a5086`: before a loop goes to a device, the way home of the rows that the program reads counts as well as their way in; and
  before it stays, the way home of the rows that lie there.
- **V8h2** `7208856`: a loop goes where its whole turns took least. The layer keeps for every loop, at every size, how wrong the model was
  about the host and about each device, and tries a side again when that costs a thirty-second. A loop's first iterations are
  measured so that one page or one lost processor no longer sends a cheap loop to a device; a device's load counts against
  the host with one device too. `clock=sim` gives the tests modelled times, and `sched-check.py` makes every choice again.
- **V8h2a** `827f2ef`: a simulated device can take another time for the iterations of a loop than its rates promise, and more for those
  that it gives back (`sim.body_each`, `sim.mark_each`): what the choice of a place has to learn.
- **V8h1** `2c68d0f`: the rules by which the choice between the host and a device learns from whole turns of a loop, with their test; nothing uses
  them yet. What a turn took over what was foreseen is kept for each side and size of the loop, one bad turn is not
  believed, and a side that lost is asked again at a cost of three per cent.
- **X284** `8d69430`: a `DPAR`, a `DPAR FOR` or an `ASYNC` in a position that is not strong is `E-EFF-7`, the code the Foundation gives
  it, in every such position and as the one message about it. As an operand, a primary or an enquiry it had other codes,
  up to three at a time (`AWAIT (ASYNC (2))` was `E-MODE-112` and `E-MODE-126`).
- **X284**, refused where it ran: a display, a `DPAR` or a `DPAR FOR` as an alternative of the operand of `LWB`, `UPB` or
  `ELEMS`, as in `UPB CASE k IN row, (1, 2, 3) OUT SKIP ESAC`. That operand is of a united mode, which none of them yields. The
  first two passed only beside a `SKIP` or a jump, a `DPAR FOR` also beside a row value. A cast makes each of them a row.
- **X280f** `b5d1118`: what the Report leaves open and no document said has its sentence in `spec/manifest.md`: a loop ends behind
  the last integer; of several specifications that take a value the first is chosen; every trim makes a name of its own;
  `XOR` and `ELEMS` are ours; monadic operators may end in `:=` or `=:`; a pragmat that is passed over may be given a
  meaning, and a program that has one is outside the promise of Beta 1.
- **X280e** `f6ac882`: a program no longer sees three names of the standard prelude: `SIMPLOUT` and `SIMPLIN`, which the Report
  hides, and `compl_parts`, a helper of ours. A program that wants such a union declares it. `NUMBER`, the union that
  `whole`, `fixed` and `float` take, is hidden in the Report too and stays: the specification writes the mode of `whole`
  with it, and the manifest names it as an extension.
- **X280d** `24d19db`: forms that no text of the language has, and that the compiler took, are refused: `LONG SHORT INT`
  (`E-SYN-101`); specified units behind `THEN` (`E-SYN-102`); a conformity clause behind the `OUSE` of a case clause and
  the reverse (`E-MODE-150`); `[ : 3] INT` (`E-SYN-28`); `a[2 @ 5]` (`E-SYN-20`); a call in brackets, `f[3]`
  (`E-MODE-151`); an operator, a priority or a module under the word of a standard mode (`E-MODE-141`); `PURE` written
  twice (`E-SYN-11`); an access clause with a name missing (`E-SYN-21`) and a module whose head calls the module itself
  (`E-MOD-8`); `NIL` as a statement (`E-MODE-115`; `--gnu` takes it); a string break without codes or without its commas
  (`E-LEX-105`); a program of units with commas and without brackets (`E-SYN-100`); a comment between `GO` and `TO` or
  behind `LONG` or `SHORT` (`E-LEX-108`); a check pragmat that ends in a comma (`E-SYN-52`); a `PURE OP` whose source is
  no routine text (`E-MODE-152`); `PUB` in an input of a session (`E-MOD-7`); a jump to a label that a nearer
  declaration of its tag hides (`E-ID-4`), which went past it. The other way round an identifier was read past a nearer
  label of its tag: it is the jump to that label now, as the Report has it, and the compiler warns of it (`W-hidden`).
- **X280c** `633749c`: a jump where a routine with parameters is required is taken where it stands, as the Report has it:
  `on_logical_file_end (f, GOTO done)` goes to `done` at once. It was made a routine that jumps when it is called, which
  it is only where a routine without parameters is required. The compiler warns where the jump is the whole of what is
  given (`W-jump`) and shows the text to write, `(REF FILE f) BOOL: GOTO done`; it is silent where the jump is one
  branch of a choice.
- **X280b** `8d185e0`: `VOID` where a mode is required is refused (`E-MODE-149`): a variable, a field, an element or a parameter
  of `VOID`, also through an indication for it. A replicator beyond the integers is refused (`E-MODE-139`); it was cut
  to its low bits, `$ 18446744073709551619d $` read as `$ 3d $`. And the front end no longer aborts where a pass
  compared two things without a word: two operators declared under reserved words beside an `AWAIT`, two modules or two
  publicized declarations whose names are missing. What has no word has a spelling for the messages now.
- **X280a** `17fec18`: a `DPAR` where a matrix is required builds it: `[, ] INT m = DPAR ((1, 2), (3, 4))` was taken and gave
  wrong values, other ones on every engine. The rows of the units are composed as those of a display are, with its check
  of their bounds. `DPAR FOR`, which yields a row of one dimension by the specification, is refused there (`E-EFF-7`).
- **V11a** `4795fac`: a list of devices (`--vec`, `PA68_VEC`) has no word `any` any more, and the selector `:hmm`, of a list or an amount, is
  refused. Both were accepted and did nothing. `:hmm` is no device's name either: the word is reserved.
- **X282b** `f70152f`: the tests and the documents for Amendment 9. The compiler did what it says already; every item of the two
  new test lists has its test. The generators write the clause after `ASYNC` in every form, and operators in up to three
  ranges against a model of the three steps.
- **X282a** `d066196`: Amendment 9 of the Foundation, the owner's text: the clause after `ASYNC` is any enclosed clause and the whole of
  it the body, the brackets of `DPAR` may be `BEGIN` and `END`, a unit that is rowed is in a strong position of the
  elements' mode, and the operator of a formula is found in three steps where a position may qualify an operand.
- **X273b** `5fad827`: a `DPAR FOR` of a few long iterations runs them side by side from the beginning. The first one ran alone until
  now, because the loop's creator measures it before it cuts the rest: two iterations of 0.8 s took 1.7 s on sixteen
  processors, and take 0.9 s. The same holds for a long iteration in the middle of a loop. A loop
  of two short iterations takes 140 instructions more, 220 in a program that has no workers yet: a twentieth.
  A program with several workers has a second thread from its first loop on, which sleeps while no loop runs: what the
  system gives to a process of one thread only (`unshare`) is asked for before that.
  A program may fork at any moment. Beside workers that are there, the child is a program with one worker, and ends with
  a message where it needs a thread of its parent's; it used to wait for good.
- **X273a** `525e889`: a `DPAR FOR` with a failing iteration no longer waits for good, as it seldom did with several workers
  where later iterations run until the failure cancels them: a part split from a chunk could hide the chunks before it
  from the join, or be left in the queue with every worker busy in what only its failure would end. The join
  looks for the least of all now, and the chunk's own worker runs what nobody has begun. A chunk is split only
  where none of its loop's waits to be taken: a loop of a million cheap iterations takes 3.6 ms for 6.1 at 128 workers.
  And a worker that sleeps at a join or an `AWAIT` above a loop is woken while chunks of it are queued.
- **X278** `8fc932f`: two threads of a program that fork at the same moment no longer leave the allocator locked for good: each
  held the lock through one word that both wrote.
- **X281** `45f3256`: the end of a launch is seen a sixty-fourth of its length late on the average, instead of up to a half: whoever waits
  naps for a 32nd of what it has waited so far, not twice as long each time, and the timer's slack is off meanwhile. The looks
  that follow each other at the beginning last a sixth as long, which many waiting tasks at once paid with processors.
- **V9b** `892b7bb`: a long `DPAR FOR` loop is divided among several devices where they have it done sooner together than the best
  of them alone: contiguous parts, cut so that all end together by the model, each a loop by copies with the captured
  rows whole. Two CUDA devices, or one of CUDA's and one of OpenCL's, share a loop so. What a part does not deliver is
  the host's. `PA68_VEC_TUNE=loops=whole` leaves a loop to one device. And a loop that every device declines
  pays a tenth of what the question cost.
- **V9e** `d3bccfa`: the result of an operation or a loop on a device with shared memory gets its block as it lies. Every used block
  was cleared by the host first, which brought its pages home, and they were moved to the device again to be written over.
  Pages that lie at home go there without their contents, by one call of CUDA's driver that `pa68devices` has proven for
  the device and the driver. A freed block with a mapping of its own is kept for the next of its size.

## 2026-12-27

- **X279** `c553ea7`: three limits of `vecdriver-check.py` on a measurement of the host are for a program that stands still, not for a
  busy machine: beside two whole checks the measurement took longer than its 20 seconds, and `check-vec` ended there.
- **V8i** `02a5d1f`: the tests of what the model of devices learns from iterations that come back no longer hang on the machine's load.
  One failed beside a busy whole check: the host's first five microseconds of a loop were one fresh page, and a cheap loop looked
  a thousand times as dear.
- **V9a** `c1b7a33`: a `DPAR FOR` loop reaches a device with shared memory (CUDA's) also where its rows are short or lie on the
  heap: by copies, as a device with memory of its own always had them. Before, such a loop stayed on the host whatever
  work it did. And of several devices each loop goes to the one that will have it done first, so that two tasks use two
  devices, and a second device goes on when the first fails. `VEC` storage lies with the device that computes reals
  exactly and reads its memory fastest, not with the first of the list. All that the drivers are asked for counts
  against the budget, and is used again instead of given back while a device is busy. A lost device ends a program only
  where the only copy of a value in use may have been there; with CUDA that was any value in shared memory. A loop that
  would run too long for a system that ends long kernels (Windows; a card that drives a screen) is not launched there.
  Two faults of 0.5.0 are repaired with it that gave a wrong value with status 0, seen on the simulated device and on
  the stand-in for CUDA's driver, not on a card. A launch was given up as late, another task found the same device lost,
  and the late launch wrote its result over a row made since. Or a driver refused a call behind a kernel that it had
  taken. And a program that failed while a future nobody awaits began its first work on a device could end with a crash.
- **X277d** `48e2613`: `sessionwait-check.py` removes the directories that the sessions it ends leave behind.
- **X277c** `48e2613`: the reference interpreter's list of the calls of routines that a file keeps takes a call off when it has returned,
  as the compiled engines' does. It compared the names of two fields, which never are the same. No program could tell.
- **X277b** `48e2613`: `getf` at the end of a stream whose last line has no newline calls the routine for the logical end. It failed with
  "reading beyond the end of the line", where the same text in a book in memory called it. `get` reads such a line whole,
  as before.
- **X277a** `48e2613`: a session gave out a routine made in a unit of a `DPAR` or the body of a `DPAR FOR` over a value of an earlier
  input, `DPAR (BEGIN PURE PROC h = (REAL x) REAL: x + k; h END, 1)`, where a program fails with `F-scope`: the routine
  uses the value that the body holds. It is `F-scope` there now too, as it was for the body of a future.
- **X275c** `80d8a4c`: Amendment 8 of the Foundation, the owner's text, with its list of tests. No mood of a file is a part of the state that is
  compared behind an event routine: one that has turned the character or the binary mood and nothing else, and yields `TRUE`,
  is the failure `F-event-not-mended` at once, as with the read and the write mood. It was called a second time before.
- **X275b** `653ef0f`: `map_real (a, sqrt)` is taken: the name of a standard routine that a pure routine may call stands for a `PURE PROC`
  wherever a routine text would, with exactly the routine's own parameters and result (Foundation 6.3, Amendment 8). `sqrt` stays a
  `PROC (REAL) REAL` everywhere else, so nothing that was accepted changes. A second name, `random`, transput and a `sqrt` of the
  program's own stay `E-MODE-3`, whose message now says why. `make check-qualify` holds generated cases to a model of the rule.
- **X275a** `dd65c08`: a routine text is a pure one in every strong position of a `PURE PROC` mode, as the Foundation has it: in
  parentheses, in a cast, as a part of a choice, before and behind `EXIT`, as the yield of `ASYNC` and of `DPAR FOR`, as the one
  element of a row, and beside a pure routine in a balanced operand. It was `E-MODE-3` or `E-MODE-127` there. Where a text is
  taken as it stands it stays an ordinary one: no program that was accepted changes. Two operators that need different operands made
  pure are `E-MODE-5`. A routine that a task makes over a value it holds, and yields, is told as `W-scope`.
- **X271** `a752f01`: the chapter on calling C (`spec/foreign_interface.md`) is a revision candidate. Every sentence of it was held against
  the engines, and a new section 1.5 says what is a promise, which refusals may be lifted and what is described only. What was
  wrong in the engines is repaired:
  - Natively a short integer beyond the sixth argument reached a C function without its extension to the whole word.
  - A callback that handed a name C had given it on to a C function could end the program by SIGSEGV: the bytes between the fields
    of a structure were cleared there, in a constant too. So could the name of a constant with a truth value that is another
    byte than 0 or 1.
  - Under `pa68run` and `pa68i` two calls that are out at once with one storage, `sem_wait` and `sem_post` say, never met, and a
    structure that C gives a callback was another one than the program's own name of it.
  - There too, inside a callback served for a thread of C's, a durable callback of the program and the routine of a kept format
    were `F-scope` though their environ lived. And a durable callback made there was called after its environ had ended.
  - In a program whose modules are compiled apart, the program's libraries stood before a module's. Where two define one symbol,
    the function of another library was called without a word.
  - There too, a C function that a module declares left truth values that were neither `TRUE` nor `FALSE` in the row behind an
    element and saw stale bytes in the padding of structures. A jump out of a callback left such truth values natively.
- **X276b** `43cba08`: the longest check, that of the foreign interface, ran its sixty transcripts of sessions one after the other. They run six
  at a time now, and its two longest tools take more programs at once.
- **X276** `d569db0`: a compilation is as fast again as it was before X264: for every operator of a formula that does not apply, the front
  end asked once more with the strength of a strong position, and it handed small routines on where a step does. The
  passes over the standard prelude did half as much again as they had to. `lookupcost-check.py` bounds their work now.
- **V8g** `141ad02`: loops that are handed a routine run on devices: `map_real (a, (REAL x) REAL: sqrt (x) + 1.0)`, a parameter of any routine
  around a `DPAR FOR`, a pure routine declared there, and routines that call others, to four deep. With `--vec` every pure
  routine used as a value has a text, and the launch puts the texts of loop and routines together. What a routine reads
  around itself goes with the launch. The report names the routine that kept a loop on the processor, its place and the
  reason. Where `sqrt` is given for a `PURE PROC`, the message says the text to write. A loop of a few long iterations stays on
  the processor: one takes no device less than it takes a processor.
- **V8g0** `ae6cccc`: the choice of a place counts quotients. One of 64 bits was counted like a sum, and those of 128 bits by a guess; now all are by
  what they cost a graphics processor and the host.
- **X274** `c49e4b6`: `map_real (a, (REAL x) REAL: x * x)` no longer copies the row `a`: a routine text written as a parameter is made into a
  routine and changes nothing, so a row variable beside it is lent to a call as beside an identifier. Fifty maps of 100 000
  reals ask for half the memory they did.

## 2026-12-26

- **V8f** `c0113f1`: the tests of loops on devices do not hang on how fast the host is
- **V8e** `f4b6933`: a computation waits for its own moves home alone
- **V8b** `048c836`: shifts, places of bits and 128-bit integers and bits on devices
- **X272** `a312eec`: what the processor can do is measured whatever runs beside it
- **X270** `3c3cb0f`: three checks no longer blame the code for the machine's load
- **X267b** `3b79a4b`: C's errno is read behind a call, by c_errno of CTEXTS
- **X267a** `cfa3a7c`: a fault inside a C function is told with the place of its call
- **X266c** `e7ee37d`: a package for gdb
- **X266b** `6ba7ae8`: unions, futures, outer variables and reals in registers under -g
- **X269c** `f8ba986`: the generator of module programs has a program for every seed
- **X269b** `33d2d46`: the report of the vector kernels counts the first search or count
- **X269a** `531084a`: the failure of an ended kept routine names where it was set
- **V8a** `462bf02`: a device marks what it does not give, the host computes that alone
- **V8a0** `f20df00`: pa68devices and memory refused while it verifies a device
- **X268** `1c81e1f`: the record in every artifact
- **X266a** `ef739b0`: -g describes a native program to a debugger
- **X264d** `053c33c`: the front end ends for every text
- **X264c** `b9abc73`: nothing is dropped because a table of the front end is full
- **X264b** `71e5ec3`: a module compiled apart publicizes variables with any rows
- **X264a** `7534d46`: under the interpreter a name keeps its scope

## 2026-12-25

- **V7e** `3d0ae23`: generated programs whose DPAR FOR bodies run on devices
- **X257i** `a127f5f`: the owner's decisions where companions and build disagree
- **X261c** `efd10ed`: a bold choice clause has the words of its own kind
- **X261b** `51a448f`: a comma between units where a series is due is refused
- **X261** `89f7934`: a clause alone in a general pattern's parentheses is one width
- **X260b** `913f8c1`: a program that prints on and on lets an end that waits go first
- **X260a** `beed150`: the end of a program waits for a write another thread is in
- **X262d** `f091427`: names of rows and structures that are read into
- **X262c** `8faf0fa`: an event routine that nobody gave is told where it is set
- **X262b** `ecb8ac5`: a refused assignation goes no further under the interpreter
- **X262a** `57be82a`: natively a name that is NIL is told wherever it is used
- **X257g2** `a92df69`: docs-check follows sections named by a number alone
- **X257h** `95029bf`: the documents that cite the six, and the roadmap
- **X257f2** `54b17a4`: spec/conformance.md: what was not named, and stale rows
- **X257f** `68e7e54`: spec/conformance.md written anew, contents unchanged
- **X257e3** `18e6a7f`: spec/manifest.md: the lines on devices
- **X257e2** `65ab6ec`: spec/manifest.md: what the build does
- **X257e** `ef4e6c2`: spec/manifest.md written anew, contents unchanged
- **X257d4** `4219150`: Companion F 5.4 says what the Foundation's 4.3 has
- **X257d3** `4c509ed`: spec/foreign_interface.md: references, examples, interfaces
- **X257d2** `016b724`: the tests of the callbacks: Companion F 10.2 and its record
- **X257d** `ae726f7`: spec/foreign_interface.md written anew, with its section 5.6
- **X257c2** `8c79bd1`: spec/modules.md: sessions, the bootstrap search, an example
- **X257c** `ed204c8`: spec/modules.md written anew, contents unchanged
- **X257b3** `c74a03d`: E-MOD-23 for records that disagree; E-MOD-10 keeps its meaning
- **X257b2** `3b8a8ac`: spec/observability.md: what is provided, and three lists
- **X257b** `6c199eb`: spec/observability.md written anew, contents unchanged
- **X257a2** `e276dab`: spec/vec.md: four sentences about the build that did not hold
- **X257a** `f1ca824`: spec/vec.md written anew, contents unchanged
- **X257g** `57872b6`: docs-check holds the documents of spec/
- **X258f** `b0a132b`: a routine text called as a unit of a DPAR is the text alone
- **X258c** `57ebe67`: the passes look through an access clause as through parentheses
- **X258b** `c91b54f`: an access clause around a display takes the mode of its position
- **X258e** `a81db23`: a routine text called where it stands keeps its environ
- **X258d** `f6d8c96`: a routine text called where it stands is not its place's value
- **X258a** `7d6a2e3`: an access clause is the clause of a cast and of a format's unit
- **X263** `b80678c`: check-septime finds the C path's switches again
- **X259b** `f65bdd2`: with --opt a variable starts afresh at every elaboration
- **X259d** `93fd19d`: a character nobody gave is a blank on a device too
- **X259a** `deb1883`: unwritten storage holds its zero pattern under the interpreter

## 2026-12-24

- **X256c** `84f929e`: the session starts the C compiler without a shell
- **X256b** `3eb3631`: both session engines elaborate --standard units at the start
- **X256a** `8ecbce1`: a program's C libraries bind the same way on every engine
- **X255l** `5413306`: a file's last line that is refused is told on every engine
- **X255k** `7cf24ff`: a picture that waits for a value keeps its place in its format
- **X255j** `64d0092`: the character and the binary mood as the Report sets them
- **X255i** `3ac5f12`: the format that begins again is the one the file then has
- **X255h** `7d7aa80`: the interpreting session keeps a file's unfinished line
- **X255g** `4488c75`: a byte 10 or 12 replaces a character of an output stream
- **X255f** `2e793ee`: Amendment 7 of the Foundation, the owner's text
- **X255e** `09eb475`: what a format-end routine reads is no change of the file
- **X255d** `222df59`: what is put over a line of an output stream that is out fails
- **X255c** `9193909`: what a collection repeated no times does is said and tested
- **X255b** `bca132d`: the empty format begins again as every format does
- **X255a** `15d07f1`: a jump out of the format-end routine is no format begun again

## 2026-12-23

- **V7d** `ce3a925`: the bodies of DPAR FOR loops run on CUDA's devices
- **X253** `0500cbf`: the checks that bound a cost say the same beside any load
- **X254** `dc48463`: the manifest and the companions say what has been built
- **X248** `81ee9c4`: an interface says whether a purity was checked or is trusted
- **X252e** `e594cba`: a linked program makes no table of a session's checks
- **X252d** `a94260e`: an object has the places of the other units' texts in its code
- **X252c** `22b7191`: a yield is judged by the environ its call stands in
- **X252b** `7dd1b64`: the places of what a module compiled apart publicizes
- **X252a** `c11a762`: the scope of a routine that one module makes over another's names
- **X251e** `1db17bc`: the priorities of GNU Algol 68's words belong to --gnu
- **X251d** `417a9b6`: SET, CLEAR and TEST of --gnu are GNU Algol 68's
- **X251c** `d0c7b68`: bits pack takes no more truth values than the width
- **X251b** `8d1d126`: bytes pack and ELEM of bytes stay inside a value unchecked
- **X251a** `68b91c1`: ELEM of bits is a subscript, outside the width too
- **X250f** `03a2fe3`: binary input gives every character that binary output put
- **X250e** `ddcee60`: what is no number stays none in the browser's engine
- **X250d** `93a1971`: binary input of every value of the two smallest reals
- **X250c** `884811f`: bits values and the least integer are read as they are written
- **X250b** `5a536ee`: complex numbers of every size on input
- **X250a** `e09d165`: the two smallest reals are read in their own formats
- **X246** `d1a761f`: a section is named with the chapter that has it, and check-docs

## 2026-12-22

- **W2** `52b9f11`: the page that runs PA/68 programs in a browser (D128)
- **W2a** `3fe5c90`: a program that uses up the browser engine's memory ends with status 71
- **X245c** `366d1ee`: the diagnostic codes frozen, and what PA/68 leaves out told
- **X245b** `366d1ee`: the diagnostic codes frozen, and what PA/68 leaves out told
- **X245d** `366d1ee`: the diagnostic codes frozen, and what PA/68 leaves out told
- **X245a** `366d1ee`: the diagnostic codes frozen, and what PA/68 leaves out told
- **X244** `b867ad3`: a long real inside a union is two integers in the C text
- **X247c** `3bcf517`: conversion keys, with the one key every channel has
- **X247b** `1e46650`: the module RANDOM is xorshift64*, every integer a good seed
- **X247a** `e54ed9a`: the Report's random numbers at every size, in whole numbers
- **X249e** `5da16c6`: a kept routine over a loop's control that has ended is F-scope
- **X249d** `43a985e`: a suggestion that is not expected on input is undefined, always
- **X249c** `66fb073`: a format's end is not mended without another format
- **X249b** `3c1983a`: reading and a movement taken back are no change of a file
- **X249a** `0dc0d45`: Foundation Amendment 6 taken in, with the tests it asks for
- **W1** `e6582b4`: the reference interpreter built for WebAssembly (D128)
- **X241c** `07ac4bb`: event not mended at the program's call of the transput
- **X241d** `bffccfd`: the lexer yields its row of tokens at its length
- **X241** `ace3331`: space before an output stream's logical end only moves on
- **X235** `67186ab`: every engine links a program's C libraries through one helper
- **X242e** `5f9914d`: the repairs of X242's review
- **X242d** `0ee561a`: D127, a failing jump names where its routine was set
- **X242c** `ed4560c`: a jump into another constituent's clause is F-scope
- **X242b** `4cf7f3b`: behind a jump to fin the particular program has ended
- **X242a** `856063a`: a deadlock a callback brings about is the user task's DOWN

## 2026-12-21

- **X240** `b2fa571`: the collector's own count, and many threads held to it

## 2026-12-20

- **X243** `343ba38`: a glossary of the project's terms (doc/glossary.md)
- **X239** `1f04eb4`: no label in an enquiry; EXIT only between a unit and a label
- **X238** `78f7e87`: the Foundation's test lists held item by item against the tests
- **X236** `103c22c`: a character under a format where its line has ended fails
- **X237** `7e2c4ed`: a kept routine over an ended clause of labels fails at its call
- **X234** `9da12cf`: a session loads its start's libraries before the first prompt

## 2026-12-19

- **X233** `bc062fa`: a durable callback names the run whose table numbers its mode
- **X232** `ee6c7a1`: a SHORT INT meets a SHORT REAL widened to binary32 first
- **X230d** `b967a3b`: the reference interpreters take an integer into a real once
- **X230c** `d5cec64`: a signalling NaN where no operation is, and where a conversion is
- **X230b** `008afaa`: through C a LONG integer meets a LONG real in the x87 format
- **X230a** `0c8d3e8`: natively two complex numbers with a NaN part are unequal
- **X229** `11562d2`: the caches of threads that end
- **X231** `a3ecf7c`: an accepted input stays as the text that ran
- **X227** `0f32b15`: AWAIT of a future that nobody gave a computation fails
- **X226** `72b8fb7`: sched-check's rare disagreements: four causes, none the rules
- **X228b** `1315d6c`: through C a real sum of PARALLEL fails where the other engines do
- **X228a** `14462b3`: the complex numbers of the two smallest sizes have FP8, FP4 parts

## 2026-12-18

- **X220f** `78a8733`: no label or completer directly in a module's prelude or postlude
- **X225c** `0de5735`: FLEX in a formal declarer is E-MODE-137
- **X225b** `1c03335`: the declarer after FUT is formal: E-SYN-55
- **X225a** `da70d74`: a formal declarer specifies a deflexed mode in the mode table
- **X224b** `fd587ca`: Foundation 1.3.1 Amendment 4 is the specification
- **X224a** `7dbe132`: our E-SYN-54 and E-SYN-55 renumbered
- **X221c** `4345e00`: complex results and the real check
- **X221b** `a4f24aa`: zero to a negative power is a division by zero (D95)
- **X221a** `4253455`: a LONG REAL denotation natively by its bits
- **X219** `99da1f6` to `0e028fd`: the front end's refusals for Beta 1 (X219a to X219f): `E-SYN-57`,
  `E-SYN-60`, `E-ID-7` on related unions, `E-EFF-2` at its edges, `E-MODE-136` in mode declarations (D121),
  `E-LEX-100` wherever a malformed sequence stands (D122)
- **X220e** `2b5d747`: the token scans of the link and the skeleton pass over pragmats
- **X220d** `0b9a455`: the range of an ELIF, OUSE or |: enquiry for the tokens
- **X220c** `89a7f09`: which module a call names, by the tokens as by the nodes
- **X220b** `bcc8bbd`: D80 at an access clause in Lindsey and Boom's order
- **X220a** `03db997`: E-MOD-6 for a module's postlude, and E-MOD-11
- **X222c** `dee4929`: a module compiled for itself keeps its checks wherever it runs
- **X222b** `9a77ac5`: one rule for found modules; a session's end and kept texts
- **X222a** `793592b`: posix_exit in an input ends the session with its status
- **X223** `b46384e`: the nightly's diff-check.py honours --no-gnu

## 2026-12-14

- **X218** `2cd6b2c`: the clash texts of mod-gen's second kind keep their clash
- **X215** `f3f24a4` to `730018f`: routines given to C functions (X215a, X215b), durable callbacks (X215c) and
  callbacks from other threads (X215d; D119, D120)
- **X212** `d67c261`: SIGN, the NaN rule, COMPL by one formula, a dimension message
- **X214b** `1a4036b`: a named book keeps its bounds when it is opened again
- **X214** `6d5a532`: the transput's differences from the Report's routines (D119)
- **X213** `1ec54c7`: an event routine that yields TRUE and changes nothing fails (D118)
- **R3** `817e9c6`: the roadmap's rewrite towards Beta 1
- **X217** `73a43b2`: the work behind 0.5.0 is 0.6.0-dev
- **X211** `8923d0c`: the source of a declaration without a declarer is a routine
- **X216** `791bea0`: check-septime through C counts the program's entry pa_program

## 2026-12-13

- **X210** `c8b2746`: the stacks a program asks for (D117 and its two addenda)
- **X206** `605d47f`: the pool's walks over a chain of task records
- **V7c** `a618382`: DPAR FOR bodies by their OpenCL C text, on OpenCL and the sim

## 2026-12-12

- **X209** `f106329`: X205's judgments asked once a node, direct calls by their yields
- **X208** `a40d602`: a module invoked through a head where an access clause stands
- **V7b** `2a2ca3a`: the bodies of DPAR FOR loops run on a device that takes them
- **X207** `f88ce34`: the GNU prelude's string to real as GNU Algol 68 has it

## 2026-12-11

- **X205** `377fb5c`: a pure routine calls no routine it receives (D116)
- **X203b** `1061683`: an exhausted stack in a task is the task's failure (D115)
- **X202** `47df5b6`: D80 across a module's boundary
- **X204** `bee9bf5`: standard environment routines as values in deterministic bodies
- **X200** `887fde7`: one rule for what applying a mode brings, at any depth
- **X203a** `28bf8cc`: where a stack ends; frames above the margin taken page by page
- **X201** `52c1593`: a DPAR FOR at a module's outermost level, apart and on the stack
- **V7a** `26237e6`: which bodies of DPAR FOR loops a device can run
- **X198** `8bb4a65`: a jump to stop or fin inside a deterministic body is E-CAP-3
- **X199** `6348cf0`: the CUDA Toolkit as a judge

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
