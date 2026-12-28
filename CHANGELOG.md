# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2026-12-28

- **V11a**: a list of devices (`--vec`, `PA68_VEC`) has no word `any` any more, and the selector `:hmm`, of a list or an amount, is
  refused. Both were accepted and did nothing. `:hmm` is no device's name either: the word is reserved.
- **X282b**: the tests and the documents for Amendment 9. The compiler did what it says already; every item of the two
  new test lists has its test. The generators write the clause after `ASYNC` in every form, and operators in up to three
  ranges against a model of the three steps.
- **X282a**: Amendment 9 of the Foundation, the owner's text: the clause after `ASYNC` is any enclosed clause and the whole of
  it the body, the brackets of `DPAR` may be `BEGIN` and `END`, a unit that is rowed is in a strong position of the
  elements' mode, and the operator of a formula is found in three steps where a position may qualify an operand.
- **X273b**: a `DPAR FOR` of a few long iterations runs them side by side from the beginning. The first one ran alone until
  now, because the loop's creator measures it before it cuts the rest: two iterations of 0.8 s took 1.7 s on sixteen
  processors, and take 0.9 s. The same holds for a long iteration in the middle of a loop. A loop
  of two short iterations takes 140 instructions more, 220 in a program that has no workers yet: a twentieth.
  A program with several workers has a second thread from its first loop on, which sleeps while no loop runs: what the
  system gives to a process of one thread only (`unshare`) is asked for before that.
  A program may fork at any moment. Beside workers that are there, the child is a program with one worker, and ends with
  a message where it needs a thread of its parent's; it used to wait for good.
- **X273a**: a `DPAR FOR` with a failing iteration no longer waits for good, as it seldom did with several workers
  where later iterations run until the failure cancels them: a part split from a chunk could hide the chunks before it
  from the join, or be left in the queue with every worker busy in what only its failure would end. The join
  looks for the least of all now, and the chunk's own worker runs what nobody has begun. A chunk is split only
  where none of its loop's waits to be taken: a loop of a million cheap iterations takes 3.6 ms for 6.1 at 128 workers.
  And a worker that sleeps at a join or an `AWAIT` above a loop is woken while chunks of it are queued.
- **X278**: two threads of a program that fork at the same moment no longer leave the allocator locked for good: each
  held the lock through one word that both wrote.

## 2026-12-27

- **X281**: the end of a launch is seen a sixty-fourth of its length late on the average, instead of up to a half: whoever waits
  naps for a 32nd of what it has waited so far, not twice as long each time, and the timer's slack is off meanwhile. The looks
  that follow each other at the beginning last a sixth as long, which many waiting tasks at once paid with processors.
- **V9b**: a long `DPAR FOR` loop is divided among several devices where they have it done sooner together than the best
  of them alone: contiguous parts, cut so that all end together by the model, each a loop by copies with the captured
  rows whole. Two CUDA devices, or one of CUDA's and one of OpenCL's, share a loop so. What a part does not deliver is
  the host's. `PA68_VEC_TUNE=loops=whole` leaves a loop to one device. And a loop that every device declines
  pays a tenth of what the question cost.
- **V9e**: the result of an operation or a loop on a device with shared memory gets its block as it lies. Every used block
  was cleared by the host first, which brought its pages home, and they were moved to the device again to be written over.
  Pages that lie at home go there without their contents, by one call of CUDA's driver that `pa68devices` has proven for
  the device and the driver. A freed block with a mapping of its own is kept for the next of its size.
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
- **X277d**: `sessionwait-check.py` removes the directories that the sessions it ends leave behind.
- **X277c**: the reference interpreter's list of the calls of routines that a file keeps takes a call off when it has returned,
  as the compiled engines' does. It compared the names of two fields, which never are the same. No program could tell.
- **X277b**: `getf` at the end of a stream whose last line has no newline calls the routine for the logical end. It failed with
  "reading beyond the end of the line", where the same text in a book in memory called it. `get` reads such a line whole,
  as before.
- **X277a**: a session gave out a routine made in a unit of a `DPAR` or the body of a `DPAR FOR` over a value of an earlier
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

- **V8f** `c0113f1`: the tests of loops on devices no longer hang on how fast the host is at the moment: every loop whose offer a test
  waits for has fixed times. On a quiet machine with a graphics card one had failed. `vec-check.py --sweep` and
  `vecdriver-check.py --sweep` hold what has none.
- **V8e** `f4b6933`: an operation of the library whose result goes home at once, and a computation that the host does because a device
  has no room for it, waited until the device had nothing at all to do, other tasks' launches included. They wait for their
  own moves home alone now.
- **V8b** `048c836`: the bodies of `DPAR FOR` loops with integers and bits of 128 bits, with `SHL`, `SHR`, `ELEM`, `BIN`, `LENG` and
  `SHORTEN` of bits run on devices, with the host's bits: 128 bits as two words, a carry by comparison, the product and
  the quotient by functions in the loop's text. The model counts what such an operation costs a device beyond the
  host. Found by its tests: the reference interpreter did not shift `BITS` and shorter ones by -2^32 and less at all.
- **X272** `a312eec`: the processor's rates in `host.record`, by which the runtime decides whether work goes to a device, no longer depend on what
  ran beside the measurement. Beside programs that want the memory they came out fifty times too low and worse, the record
  stayed, and work could go to a device up to fifty times slower. The rates are the best of several passes now, the
  costs of a division are formed within a round, and a record measured on a busy machine is preliminary: it is taken for a
  minute, and then the processor is measured again. `pa68devices --measure host` on a quiet machine makes one that is kept.
- **X270** `3c3cb0f`: three checks no longer fail because other programs want the machine's memory. `schedscale-check` counts the
  instructions that the scheduler of shared memory adds to an operation, and `watchcost-check` those of some values and
  returns at the bottom of a deep recursion; both compared times. `coexec-check` measures the cost of a division again, and
  bounds it in the record of its device: beside such programs that figure was up to a thousand times too large, and the
  model then rightly divided nothing.
- **X267b** `3b79a4b`: C's `errno` can be read behind a call: `INT error = c_errno` of the library module `CTEXTS`, with `c_error_text (error)`
  for the C library's words and `clear_c_errno` for functions such as `strtol`. It holds until the next call of a C function,
  transput or a wait, on every engine, also for a call marked `BLOCKING` that ran on a thread apart: the runtime keeps
  the value over its own work (memory, collections, callbacks of other threads, devices). A call that is given a copy of a row pays
  twelve instructions, a call with a callback some more, and other calls nothing. A program that
  accesses `CTEXTS` and declares one of the three names outside the access clause gets the module's inside it.
- **X267a** `cfa3a7c`: a C function that ends the program by a signal is told: `prog.a68:12:7: error E-RT-2: a segmentation fault (SIGSEGV) while the
  C function strcpy ran in task main`, behind everything the program has printed, which was lost before. The process still ends by
  the signal, so a shell, a debugger and a core file see what they saw. A callback, a task, a constituent's call on a thread
  apart and a session have their own place, whatever the function has done to its stack. A call pays two instructions for it.
  A fault of the program's own code, a signal sent from outside and a library with handlers of its own are as they were.
- **X266c** `e7ee37d`: `tools/pa68-gdb.py`, a package for `gdb`: unions, rows inside rows, routines and futures are written as the
  language has them, rows whose elements lie apart can be printed, and `pa68 tasks`, `pa68 task path`, `pa68 futures`
  and `pa68 environ` tell of the logical tasks and the environs. An installation has it under `share/pa68/gdb`.
- **X266b** `6ba7ae8`: with `-g`, `gdb` shows unions by the constituent they hold, routines with their names, and what a future has come to;
  in a routine what it applies of the routines around it and of modules, in a parallel or concurrent body what it takes from
  outside, and reals that live in registers. A name is that of the declaration which the text sees there: what an access
  clause reveals is shown in the clause.
- **X269c** `f8ba986`: the generator of module programs has a program for every seed. One in some ten thousand found none among the 200
  candidates it drew, by chance alone, and ended the tool, and with it the lane of a validation. It goes on drawing now
  and says which programs took more. The programs of every other seed are what they were.
- **X269b** `33d2d46`: the report of `PA68_VEC_VERBOSE=1` counts the first call of the processor's vector kernels too where it is a search
  for a character or a count: a program with one such call said that none was taken.
- **X269a** `531084a`: when a file calls an event routine, or a routine of its format, whose environ has ended, the message says where
  the routine was set: `...; the routine set at prog.a68:8:19`, the call of `on_line_end`, or that of the `putf` that gave
  the file the format. It named only the place in the standard prelude where the failure is raised. The words are those
  of a jump that fails in such a routine. A call that does not fail costs what it did.
- **V8a** `462bf02`: an iteration of a `DPAR FOR` loop that a device does not vouch for (a check that fails, a value that is no
  number) is marked, and the host computes the marked iterations alone, with the program's own code: the values and the
  failure with the least index are the host's, and the device's other results stay. Before, the whole rest of the loop was
  computed twice. A loop with more of them than a launch can name is computed from the first of them on, and the model
  counts what came back of a loop before it offers the loop again. The simulated device can be lost at a move home.
- **V8a0** `f20df00`: `pa68devices` ended with "free(): double free detected" on the program's error stream where a device refused
  memory at the beginning of its verification; the device's record says now that it was refused.
- **X268** `1c81e1f`: every object, interface and program says under what it was made: the version of the baseline manifest, the
  profile, the memory model, the checks, the engine, and whether the optimiser has run. `PROGRAM --pa68-record` prints it,
  for each unit of the program, and `pa68nc --pa68-record FILE` reads it from a file. A link refuses an object of another
  manifest or memory model, or without a record, with `E-MOD-23`: until now objects of an earlier release were linked with
  the runtime of this one without a word. Objects and interfaces made before must be compiled again.
- **X266a** `ef739b0`: `pa68nc -g` describes a native program to a debugger: `gdb` shows parameters, variables and identities with their
  modes, rows with their bounds, strings as text, structures by their fields, and says of a variable without a value
  that it has none. The program's code and data are the same with and without the switch. Unions, routine values and
  futures are named and not shown yet; `pa68cc -g` puts the lines of the source into the C text (`doc/native/debugging.md`).
- **X264d** `053c33c`: the front end ends for every text: a question about a mode is asked once for each mode, there and in the emitters. Unions
  that contain each other took all the storage there is, or the compiler died, where `E-MODE-2` was due; so did a C function's
  mode that holds itself. Legal texts did not end either: fourteen rowings behind fourteen names, sixteen choices inside one
  another as an operand, eighteen unions each of all before it, ten structures of eight fields, each the one before
  (`print` of it, or any mention of it natively). An operator of an outer range is hidden, and a union refused, behind any
  number of names. Structures more than twenty deep are transput. `E-EFF-2` no longer hangs on which of two modes is used
  first. A module text in `--supper` or `--point` stropping given with `-c` is refused; it became an object without an interface.
  Values of a gibibyte are laid out natively, and one of two is refused by its mode's name (`E-MODE-148`).
- **X264c** `b9abc73`: nothing is dropped because a table of the front end is full. Two of the losses gave a wrong result without a word, on every
  engine. An error behind 100 warnings of the parser (100 semicolons before an `END`), or behind 200 of the coercer, was not
  told, and the program was compiled and run. A routine called as a statement behind 63 names or more (`REF REF ... PROC
  VOID p`; `p;`) was not called. Besides, a coercion of 32 rowings or more lost its value or ended the compiler; a choice between
  unions of many row modes was refused under `UPB`; two related operators, one of them behind 64 names or more, were taken;
  and the front end did not come to its end where a value of `MODE A = REF A` was used.
- **X264b** `71e5ec3`: a module compiled apart can publicize a variable whose mode has a row without bounds: `REF [] INT`, `PROC ([] INT)
  INT`, a structure, a union or a future with one inside. Its interface had bounds there, and every program that accesses
  the module was refused with `E-MODE-137` or `E-SYN-55`. `publics-gen.py` writes such variables.
- **X264a** `7534d46`: under the reference interpreter a name had another scope than on the compiled engines in three places, and was given to
  an older name where they fail with `F-scope`: the name of a string or a book of three rows that a file was associated
  with, which counted as made on the heap from then on; the row of the fields of a row of structures (`names OF
  records`), which had the scope of its values; and the row, the element or the field made from a name that C gives a callback.

## 2026-12-25

- **V7e** `3d0ae23`: `make fuzz PROFILE=vec SEED=n COUNT=n` runs generated programs whose `DPAR FOR` bodies devices compute: the
  simulated device in its forms and the stand-ins for the drivers of CUDA and OpenCL. The interpreter's values are the
  authority, bit by bit; every line that a run writes and what became of each body are held as well, and a class of loops
  or an outcome that a batch lacks is a failure. `make check` has a fixed batch (`check-vecfuzz`), the nightly matrix
  others by its date. `make fuzz-vec-device` runs programs that end on the machine's own graphics processor, on demand
  only. The stand-in for OpenCL and the strict simulated device now tell a read beyond a launch's arguments. The
  published skill says what makes a loop eligible, how to see it, and what gives a body back.
- **X257i** `a127f5f`: the owner has decided the twelve points where a companion of `spec/` and the build disagree. The texts say now what is there: a dump tool
  for every stage, the first of two places for a module, six intrinsics, integers that wrap with the check off. Four things are still to be built
  before 1.0 and named so: the record of an artifact, the message at a fault in C, C's `errno`, and debug information for native programs.
- **X261c** `efd10ed`: a bold choice clause has the words of its own kind: `ELSE` and `ELIF` in a case or a conformity clause, `OUT`
  and `OUSE` in a conditional clause are refused, `E-SYN-10`, with the word that is due. They were taken for one another.
  A program that has one writes the other word: `CASE k IN a, b OUT c ESAC`.
- **X261b** `51a448f`: a comma between units where a series is due is refused, `E-SYN-100`: in an enquiry, in a `THEN`, `ELSE`, `OUT`,
  `WHILE` or `DO` part, and in the brief forms. Every engine took it for a semicolon, in the releases too, so that
  `IF b THEN 6, 5 ELSE 7 FI` yielded 5; the Report has no such text. In a program that has one, write a semicolon, which
  does what the comma did, or parentheses where a display was meant: `THEN (6, 5)`.
- **X261** `89f7934`: a clause that stands alone in the parentheses of a general pattern is one width whatever commas it has:
  `$ g (INT a = 1, b = 5; a + b) $`, `$ g (k | 5, 7) $`, `$ g (ACCESS A, B (five)) $`. The text of the format counted
  every comma of the outermost level as one between two widths. The widths that were not there were taken from the
  replicators that follow, a wrong output without a word, or the value failed with "a format lacks the routine of a
  replicator". A choice clause beside another width, `$ g (b | 5 | 6, 2) $`, did so too and is refused now.
- **X260b** `913f8c1`: whoever prints lets an end that waits go first. Without that an `exit` called by another thread took effect,
  in a program that prints on and on, only when it happened to find the lines' lock free.
- **X260a** `beed150`: the end of a program waits for a write of its output that another thread is in. A worker with a future that
  nobody awaits writes the program's lines out before it calls a C function; where the program ended meanwhile, by its
  last unit, a jump to `stop` or an exhausted stack, those lines were lost, with status 0, and a refusal of that
  write was not told. The end now takes as long as that write, as in a program with one thread, and of two ends the first decides.
- **X262d** `f091427`: reading into a name of a row or a structure that is `NIL` went on without a word on every engine, and the items
  behind it got its values: `get (f, (nowhere, n))`. It is `F-nil-dereference` now, before anything of the list is read.
  And the compiled engines passed over names of rows and structures that a row, a structure or a united value holds
  (`[] REF Point corners = (a, b); get (f, corners)` read nothing); they read into them as the reference interpreter does.
- **X262c** `8faf0fa`: an event routine that nobody gave (`PROC (REF FILE) BOOL p; on_line_end (f, p)`) is `F-undefined-value` where it is
  set, on every engine. The compiled engines took it: the file had no routine then, or failed at the event with a message
  about the position.
- **X262b** `ecb8ac5`: in an interpreting session an assignation of a structure, or of a row of structures, that was refused at one field
  still assigned the fields behind it. It assigns nothing behind the refusal now, as in a compiled session.
- **X262a** `57be82a`: natively a name that is `NIL` ended the program with a segmentation fault, and what it had printed was lost, in
  two cases: where the bounds of its row were asked (`UPB a`, also at the head of a loop), and wherever a name taken out
  of a row or structure value was used, such as the end of a list walked by its values. Both are `F-nil-dereference`
  now, behind the output. A variable's bounds are asked without a test. Through C the message is "bounds of NIL", as on
  the other engines; a file that is `NIL` is told as such by the reference interpreter too.
- **X257g2** `a92df69`: `make check-docs` follows the sections that the documents of `doc/` and `spec/` name by a number without a file's name (“manifest §7”,
  “§3.4”), asks the contents of `spec/` for their numbered sections of the second level too, holds a row's “below” to a heading behind it, and tells
  a word of history or measurement at the head of a sentence.
- **X257h** `95029bf`: the roadmap names what the companions ask for, the build does not have and nobody has decided; `CONTRIBUTING.md` says how the
  conformance statement marks what is not there.
- **X257f2** `54b17a4`: the conformance statement names what the companions ask for and the build does not have: the record of an artifact, `pa68 --dump`, parts
  of the dumps and of the debug information, the diagnostic of a fault in C. Rows on `errno`, the search path and the first stage's functions.
- **X257f** `68e7e54`: the conformance statement (`spec/conformance.md`) written anew with its contents, its statuses and its numbers unchanged: a table of
  contents, small tables by subject, the long cells under headings of their own, no history.
- **X257e3** `18e6a7f`: the manifest has the lines on devices that section 8 of `spec/vec.md` had ready for it: arithmetic, memory, and which work goes to a
  device.
- **X257e2** `65ab6ec`: the manifest says what the build does where its text had fallen behind: how wide values are stored, where a parallel clause changes,
  how many workers a program has, which engines check overflow, what a compiled program needs, which codes have no test. New are the zero
  pattern of storage that nobody has written, mode by mode, and three depths at which the coercer refuses a program.
- **X257e** `ef4e6c2`: the baseline manifest (`spec/manifest.md`) written anew with its contents and its numbers unchanged: a table of contents, the long
  cells of its tables under headings of their own, no history and no measurement.
- **X257d4** `4219150`: the companion on the foreign interface says in 5.4 what the Foundation's 4.3 has: a constituent inside a call of foreign code is
  terminated when that call returns, one marked `BLOCKING` included.
- **X257d3** `4c509ed`: in the companion on the foreign interface two references lead to the bootstrap subset again, the examples run as they
  stand, `E-FFI-17` has its row, and what an interface records of `PURE` and of libraries is said as it is. A C function sees the zero
  pattern of what the program has not written, a blank for a character.
- **X257d2** `016b724`: the companion on the foreign interface lists the tests of the callbacks (its section 10.2, which the Foundation cites);
  `doc/testlists.md` answers every item, `make check-testlists` holds the two together, and five tests that the list asks for are new.
- **X257d** `ae726f7`: the companion on the foreign interface (`spec/foreign_interface.md`) written anew with its contents and its numbers unchanged; the rule
  that a jump, a failure or a stop out of a callback waits for the call's return has the section 5.6 that the Foundation cites.
- **X257c2** `8c79bd1`: the companion on modules: a session elaborates the postludes at its end, the example of a module runs, and where the bootstrap
  compiler looks for a module is said as it does.
- **X257c** `ed204c8`: the companion on modules (`spec/modules.md`) written anew with its contents and its numbers unchanged: a table of contents, the
  rules of the extensions and the implementation status under numbers of their own (7.1 to 7.9, 10.1 to 10.12).
- **X257b3** `c74a03d`: units whose records disagree on the manifest version or the memory-model mode have a code of their own, `E-MOD-23` (reserved). The
  companion on observability gave them `E-MOD-10`, which Companion M has for a trust status that is not permitted; that companion's table names
  the new code too.
- **X257b2** `3b8a8ac`: the companion on observability says what PA/68 provides of it today: its last section stood as at the first stage (no check
  selection, one task, no debug information). Two failure classes, what `bounds` and `undefined` cover and three kinds of the token dump are named.
- **X257b** `6c199eb`: the companion on observability (`spec/observability.md`) written anew with its contents and its numbers unchanged: a table of
  contents, a heading for every topic, tables where a sentence listed what each part is; dates, stages and decisions are gone.
- **X257a2** `e276dab`: Companion V said four things of the build that did not hold: where the items of `PA68_VEC_TUNE` are listed, that whole-row work
  is always done on one side, that `:hmm` reaches the host's pages, and how the files of facts are kept.
- **X257a** `f1ca824`: Companion V (`spec/vec.md`) written anew with its contents and its numbers unchanged: an item of a section is a subsection of its
  own, what PA/68 provides stands at the end of each section, and dates, releases, decisions and slices are gone.
- **X257g** `57872b6`: `make check-docs` holds the documents of `spec/` beside the Foundation and the assessments by the rules of `doc/`: paragraphs
  of one thought, a heading for every topic, no name of a slice, no decision, date or measurement; every numbered section is linked from
  a table of contents, and their examples are run.
- **X258f** `b0a132b`: a routine text called as a unit of a `DPAR` where a pure routine is wanted, `DPAR (PURE PROC INT: (INT w = v; ...), 2)`,
  applies the value that a `DPAR FOR`, `DPAR` or `ASYNC` around it holds of a variable `v`. Since 0.2.0 it took the variable
  itself: another result on each engine without a word, and through C the C compiler refused the text. Such a unit may
  also yield a routine over what the routine around declares, which was `E-IR-4`.
- **X258c** `57ebe67`: the rules of pure routine texts and deterministic bodies look through an access clause as through
  parentheses: a routine of the text's own may be called behind one (`ACCESS M (f) (x)` was `E-EFF-4`). A routine that calls
  itself out of an access clause is no longer tested for its declaration, and an interface marks what stands in one as it
  marks what stands in parentheses.
- **X258b** `c91b54f`: an access clause around a display, an empty display or a `DPAR FOR` takes the mode of its position also as an
  alternative of a choice clause and as the last unit of a range (`(b | ACCESS M (1, 2) | (3, 4))`,
  `BEGIN INT k = 5; ACCESS M (k, 2) END`), as that clause does. It was refused with `E-MODE-128`, `E-MODE-118` or
  `E-EFF-7`.
- **X258e** `a81db23`: a routine text that is called where it stands may apply what the routine around it declares
  (`PROC p = (INT d) INT: (INT y = (INT: d + 1); y)` was `E-IR-4`) and what a module invoked on the stack publicizes
  (`E-IR-7`): the scope of its yield was read for the environ of the text.
- **X258d** `f6d8c96`: a routine text without parameters that is called where it stands (`INT x = (INT: x + 1)`) is no longer taken for
  the routine of the declaration it stands in: such an application of `x` is warned and fails (it printed 1), what the
  declared routine yields is checked for its scope (a name outlived its range), and a module compiled apart may declare one
  (the link found no such symbol). A pure routine declared so is no member of a recursive group: one that calls itself,
  `PURE PROC (INT) INT fact = PURE PROC (INT) INT: (INT k) INT: ... fact (k - 1) ...`, is refused with `E-PURE-3`. It ran at
  the outermost level; inside a routine it died natively and gave a wrong value under the interpreter. The text itself as
  the source, `(INT k) INT: ... fact (k - 1) ...`, is the way to write it. Refused likewise, though it ran, is a routine
  that calls itself, or is applied before its definition, where a neighbour in the same declaration calls a text
  (`f = (INT n) INT: ... f (n - 1) ..., g = PURE PROC (INT) INT: ...`): every member of a group is a pure routine text
  (Foundation 6.2.3), as was asked of any other neighbour (`g = sq`). A semicolon or a declarer of its own for `g` avoids it.
- **X258a** `7d6a2e3`: an access clause may be the clause of a cast (`INT ACCESS M (one)`, `REF INT ACCESS M (x) := 3`,
  `VOID ACCESS M (...)`), which was `E-SYN-29`, and stand without parentheses as the clause of a format's replicator,
  format pattern or width (`$ n ACCESS M (one) d $`), which was `E-LEX-107`: it is an enclosed clause (Lindsey and Boom
  1.2.2.A). The mode in front of it is looked up around the clause, not in the module. The parser asks one question
  now where it had two lists of the symbols that begin an enclosed clause.
- **X263** `b80678c`: `make check-septime` finds the C compiler's switches in `pa68cc` again and times the programs through C. Since
  X256c the wrapper calls the compiler in a routine of its own, and the tool stopped before its first program there; the
  quick checks ask for the switches now (`--show-flags`).
- **X259b** `f65bdd2`: with `--opt` a variable declared without a value starts afresh at every elaboration of its declaration. It kept
  what the last turn of a loop, a jump back, or another iteration of a parallel loop had left there, on every engine: the
  optimiser replaces the variable by a place in the frame, which is cleared once a call. A flexible row with bounds of its
  own keeps its generator, and with it its bounds and the failure of a row that cannot be had. Such bodies may run on a
  device now.
- **X259d** `93fd19d`: a character that nobody gave a value is a blank in the body of a parallel loop on a device too, as on the host: a
  `SKIP`, or a choice clause without the part that would yield. It was the character with the code 0.
- **X259a** `deb1883`: storage that nobody has written holds the zero pattern of its mode under the reference interpreter too, wherever
  it is read. It held a mark that each reader had to translate: a row of characters came as `???` where it was printed,
  joined, compared or searched, a C function saw a null character for a blank, and an unwritten `LONG BITS` taken as a
  row of truth values ended the first-stage interpreter. The pattern is written where the storage is made.

## 2026-12-24

- **X256c** `84f929e`: the interactive engine starts the C compiler, `readelf` and `objcopy` without a shell, so `TMPDIR` may name a
  directory with a blank, a quote, a semicolon or `$(...)`, which was run as a command; the wrappers and the link helper
  take such names too. A C symbol `main` in a hole is `E-FFI-17` on every engine (a linked program called itself, an
  interpreter crashed), no engine exports its `main`, and an input whose object cannot be built leaves nothing behind.
- **X256b** `3eb3631`: a unit given to a session with `--standard` is treated as one given with `--prelude`, by both engines: elaborated
  before the first prompt, told once where it does not compile, and the session does not begin (status 2) where it fails
  or stops. The interpreting session left it to the first input, whose failure it seemed, told an error at every input
  and nothing without one.
- **X256a** `8ecbce1`: a program's C libraries find one another's functions and objects by one rule on every engine: the preloaded
  ones, the program's in the order named, the C library, their dependencies. Under the interpreters a library's own calls
  went to the interpreter and its C library first, also calls of its own functions; in linked programs the program's own
  routines, `main` and the runtime were in the libraries' way, and a hole onto `floor`, `cbrt` and fifty more of libm was
  bound to copies that the system layer's language brings (898 of 2000 cube roots had another last bit). The interpreters
  load the libraries under a root object, bound deeply, and export the runtime's names alone (3841 became 700). What still
  differs there (functions the runtime calls, a library's own `malloc`, `dlopen`, sanitizers) is in `doc/foreign.md`.
- **X255l** `5413306`: a file's last line that the system refuses at the end of the run is told by the reference interpreter and
  by every session too, with status 1 (D73). They ended with 0 and without a word, the compiled engines told it. Where
  several files are refused, each engine names the one with the least descriptor.
- **X255k** `7cf24ff`: a picture that waits for a value, taken when a format pattern's routine transputs under the same format,
  is read where it stands in its own format, and comes behind the format that the pattern yields. It was read in the
  text of whatever format had been begun meanwhile, or came first: `$ f (r), "<" n (one) d ">", "(" n (one) d ")" $`
  gave `<1>(2)3!` for `<1>2!(3)` without a word.
- **X255j** `64d0092`: `put`, `putf`, `get` and `getf` end the binary mood, `put_bin` and `get_bin` the character mood, and
  `reset` both, as the Report has it (RR 10.3.1.4.l, m, 10.3.1.6.j). The binary mood stayed set behind characters.
  That is seen by an event routine alone: one that puts in binary and then a string of no characters has changed
  nothing now, and one that turns the mood of a value in the making has.
- **X255i** `3ac5f12`: where the routine for `on format end` gives the file a format and yields `FALSE`, that format is used
  from its first picture on, as the Report has it. Its first picture came twice: `$ "a" d, "b" d $` wrote `a1a2b3` for
  `a1b2a3`.
- **X255h** `7d7aa80`: the interpreting session keeps the unfinished line of a file from one input to the next, as the compiled
  session does: a `backspace` in the next input failed, or what was put behind it went to the wrong place. Finished
  lines are in the file after every input. A line that the system refuses is given up where it is refused, as in the
  compiled engines, and nothing of it is kept behind that place. A transcript of `tests/repl` may have a `NAME.left`,
  what the session leaves in its directory.
- **X255g** `4488c75`: a character 10 or 12 put over a character of an output stream, behind `backspace` or `set char number`,
  takes its place, as the Report has it. As text it ended the line behind what stood there, so the file held another
  value; `put bin` refused it with `F-transput`, and does it now. `newline` and `newpage` end the whole line as
  before.
- **X255f** `2e793ee`: Amendment 7 of the Foundation, the owner's text: a format that begins again after `FALSE` and comes to
  its end for the same value with nothing of the file changed is a failure (§3.8). `doc/testlists.md` names the tests
  of its list, and the manifest and the conformance statement have the rows.
- **X255e** `09eb475`: what the routine for `on format end` has read is no change of the file any more when the format begins
  again: a routine that reads, goes back and yields `FALSE` was called for ever, and fails with `F-event-not-mended`
  at the second end. One that reads on moves the position, which is a change. The read and the write mood are no part
  of the comparison.
- **X255d** `222df59`: what is put before the end of a line of an output stream that is out already fails with `F-transput`,
  "writing over what has been written out". It was written behind the line without a word:
  `put (f, "125"); backspace (f); flush (f); put (f, "6")` made 1256. A read of the same file, or a prompt before a
  read of the standard input, had the same effect. Behind an input of a session the standard output stands at the end
  of the line that the session has shown.
- **X255c** `9193909`: `doc/transput/formats.md` says what a collection repeated no times, or a negative number of times, does:
  it is passed over, and the insertions around it are written. A test holds it.
- **X255b** `bca132d`: the format `$ $` is one empty picture and begins again as every format does: its second end with nothing
  changed is `F-event-not-mended`, where it was `F-transput`, "the format is empty", at the first, also where the
  routine for `on format end` had changed the file.
- **X255a** `15d07f1`: a routine for `on format end` that ends in a jump is called again where the next value meets the same
  end. The program failed there with `F-event-not-mended`, as if the format had begun again with nothing changed. The
  two ends of a format that begins again are compared for one waiting value: a value that is transput, and a jump, end
  the comparison, and a transput inside the routine has its own.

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

- **W2** `52b9f11`: the page that runs programs in a browser on W1's engine (decision D128; `doc/web.md`, "The page"): twelve
  examples of our own (`web/examples`, none of them with a `LONG REAL`), a program and an input box, Run and Stop, the
  Report profile, the GNU additions and the overflow check as settings, the diagnostics apart from the output with
  positions that lead into the program. A run is in a worker, in a fresh instance; a Stop makes the next worker from what
  the page holds. The page loads nothing from another host, sends and stores nothing, and names the release in every
  address. `make check-webpage` tries the packed page through its own worker under Node and, where `WEB_BROWSER` names
  one, in a headless browser by keys and clicks; `make check-examples` runs the examples on every engine. `make
  web-package` writes a release's web package, its notices held to what the linker put into the module, and
  `.github/workflows/pages.yml`, started by hand, publishes a release's package on GitHub Pages.
- **W2a** `3fe5c90`: a program that uses up the memory of the browser's engine ends with status 71, whatever the length of what it
  makes. Where a run of the collector's granules was asked for at the end of the 4 GiB, the sum of an address and a
  length was 2^32 and more, a small number in 32 bits: a run beyond the arena was handed out, and the program ended with a
  panic of the system layer ("attempt to divide by zero", status 70) or not at all. The collector takes no mapping that
  reaches the end of the address space now. `tests/tools/webfull-check.py`.
- **X245c** `366d1ee`: `doc/differences.md` says what PA/68 leaves out and what to write instead: the constructs of modules, of
  bodies and of a session that are refused, RES stropping, the tools that are not there (JSON, warnings as errors,
  recording and replay), the C path, which has no garbage collector, C functions with any number of arguments; and that
  a program without `BEGIN` and `END` and a semicolon before a closing symbol are accepted. Its examples are run.
- **X245b** `366d1ee`: the diagnostic codes are frozen: from Beta 1 on every code keeps its meaning, its class and its number, the
  specification's numbers below 100 and the implementation's from 100 on. `tests/codes.frozen` has a line a code with
  its title, the rows of `doc/diagnostics.md` begin with it, and `make check-codes` refuses a code that is removed,
  renumbered, given to another condition or another class, and a new one without a line. Two numbers had been given
  again before that: `E-SYN-54` and `E-SYN-55` of 0.3.0 to 0.5.0 are `E-SYN-61` and `E-SYN-62`.
- **X245d** `366d1ee`: an integer raised to a negative power (`2 ** -1`) is `F-undefined-value` on every engine, under every check
  set: the Report gives it no value (RR 10.2.3.3.p). It was `F-integral-overflow`, also where the overflow check is off.
- **X245a** `366d1ee`: `E-EFF-100`, a code of its own for a bound that is a routine (it declares, loops, generates locally, holds
  a routine text or applies its own mode again), of a mode declared outside an `ASYNC` clause or a pure routine text and
  applied inside it: it was told as `E-EFF-4`, a call of what is no pure routine. What is refused has not changed.
- **X244** `b867ad3`: through C a united value that held something else than a long real could lose six of its sixteen bytes where a
  routine asked for the long real in it and copied the value: GCC copied the union through its `long double` member, ten
  bytes (its bug 58416, in every release tried).  A right program failed with `F-scope` or computed wrongly, with and
  without the optimiser, from `-O1` on; the reference interpreter compiled through C failed at its first instructions.
  The native engine was right.  In a union a `LONG REAL` is two integers now (`pa_lreal_boxed` in `rt/c/pa68rt.h`), and a
  structure that holds one has a second form for this place, of the same layout; no union of a C text holds a `long
  double` (`tests/tools/unions-check.py`).  `check-c` compiles the reference interpreter through C and runs the run tests
  on it (`check-interp-c`), and the generated programs have united values with long reals.  A recipe that runs parts of
  a check side by side ends them when it is interrupted (`tools/parts.sh`).
- **X247c** `3bcf517`: conversion keys (RR 10.3.1.2.d, bb, 10.3.1.3.j, dd): `standconv` yields the key of a channel, `make conv`
  gives it to a file. There is one key, the one every channel has: a character is its own external character. Another
  key, which only a program that spells the prelude's structures can make, is undefined. Given again in an event routine
  it mends nothing. `tests/transput/conversion_key.a68`, `fail_not_mended_conv.a68`, `fail_conv_other.a68`,
  `fail_conv_closed.a68`.
- **X247b** `1e46650`: the module `RANDOM` is the generator its text named, xorshift64*: the value of a state is made of its
  product with the generator's constant (the bare state's upper bits were taken), and `seed_of` gives an integer an
  output of SplitMix64 (it gave its absolute value with the last bit set, so that the first value of every small seed
  was next to 0, and `n` and `- n`, `2 n` and `2 n + 1` had one seed). The values drawn from a seed are other ones.
  `tests/lib/random.a68`, the model in `tests/tools/random-check.py`.
- **X247a** `e54ed9a`: `L next random` and `L last random` at every size (they were declared for `REAL` alone), and `L random` as
  the Report has it, `L next random (L last random)` (RR 10.2.3.12.k, 10.5.1). The other five sizes drew from a
  generator of the engines, one state for all of them, a `REAL` in the runtime and a `LONG REAL` in the interpreter, so
  that the engines parted, and a draw could be 1.0 at the short sizes. One text of the prelude now, in whole numbers: a
  generator modulo `L max int + 1` of full period for every size, no two of them with the same numbers, the real cut to
  the steps its format has just below 1, so that every draw is below 1 and as likely as another. The draws of `random`
  itself are what they were. The hole `random` is gone from the engines and the runtime. `tests/run/random_sizes.a68`,
  `random_sizes_long.a68`, `random_apart.a68`, `tests/fp/random_long.a68`, `tests/tools/random-check.py`.
- **X249e** `5da16c6`: an event routine, or a routine of a format a file keeps, over a loop's control or the specification of a
  conformity clause that has ended is `F-scope` where the file calls it, as over any other environ that has ended; it
  ran where the block around lived, and failed inside a clause of labels only. A loop whose control such a routine
  applies enters its age beside the frame's brackets, once for the loop, and an alternative likewise; every other loop
  and alternative compiles as before. `tests/run/fail_event_loop*.a68`, `fail_event_specification*.a68`,
  `fail_format_scope_{loop,specification}.a68`, `event_loops.a68`, `tests/ir/kept_environs.a68`,
  `tests/repl/event_loop.in`; `event_alive.a68` (b) and `labels_kept.a68` (e) call their routines while the loop runs.
- **X249d** `43a985e`: a routine for character errors that yields TRUE with a character that is not expected is `F-transput`
  always (RR 10.3.3.2.a, 10.3.5.2.b: the Report tests the suggestion once and calls undefined; Foundation 3.8 leaves the
  event out): it was `F-event-not-mended` where the routine had changed nothing of the file.
  `tests/transput/fail_char_unexpected*.a68` in the place of `fail_not_mended_char*.a68`.
- **X249c** `66fb073`: a format-end routine that yields TRUE and gives the file no other format is `F-event-not-mended` always,
  at the program's call of the transput (Foundation 3.8; RR 10.3.5.b): where it had changed something else of the file
  PA/68 said "the format is exhausted" (`F-transput`), and where it had closed the file or given it a book without a
  format, that there is no file or no format. `tests/transput/fail_format_exhausted.a68`,
  `fail_format_end_*.a68`, `format_end_given.a68`.
- **X249b** `3c1983a`: what an event routine has only read, a movement it took back and a value that takes no room are no change
  of the file (Foundation 3.8, Amendment 6): a routine that yields TRUE behind nothing else is `F-event-not-mended` at
  the first test, where PA/68 called it again. What is written stays a change, the position back or not, and a routine
  given again is the same one wherever it is given (its text and its environ). The place reached in a format is the
  position and the turns of every format that is open; a picture that a transput of no values took ahead is not
  reached. `tests/transput/fail_not_mended_*.a68`, `event_written.a68`, `event_given_other.a68`, `event_places.a68`;
  `event_mended.a68`'s cases (o) and (p) are failures of their own.
- **X249a** `0dc0d45`: Foundation Amendment 6 (the owner's text): a profile is a program's alone and a module is extended-profile
  text in every compilation, so no collision with a reserved word arises on import and `E-LEX-1` is retired; §3.8
  compares the state of the file. The companions' passages stand as the owner's entries have them. Tests that §10.3
  asks for: the seven words declared by a program in each profile (`tests/run/report_words.a68`,
  `fail_reserved_words.a68`), and by a module found by a program, compiled for itself and read through an interface
  made before a word was reserved (`tests/mod/fail_reserved_*.a68`, `tests/sep/reserved_words`).
- **W1** `e6582b4`: the reference interpreter built for WebAssembly, the engine of a page in a browser (decision D128;
  `doc/web.md`): `make web` compiles the stage-1 `pa68run` through C for `wasm32-wasip1` (`pa68c --target=wasm32-wasip1`,
  whose differences from x86-64's C text stand in one place of the C backend) with wasi-sdk's clang, the runtime in a
  configuration of its own (`rt/c/pa68web.c`: one thread, no signal, no C function) and the system layer for WASI;
  `web/pa68.js` answers WASI from a file system in memory, in a page's worker and under Node (`make check-web`, the run,
  transput, library and module tests and the corpora; what that configuration refuses is listed in
  `tests/web/refused.txt`). Where the host's `long double` is not the x87 format the interpreter refuses `LONG REAL` at
  the program's first instruction that makes, holds or takes one, and the short random generators, whose sequence it
  computes there (`F-implementation`, `tests/web`; with `--opt` no such routine is put in place). The PA/68 variant of
  HOSTTEXT asks the system layer whether a descriptor is a directory and where a link leads (C's `fdopendir` and
  `readlink` cannot be declared for a 32-bit host); `tests/run/real_shorter.a68`, `read_directory.a68`. The toolchain:
  `contrib/download_prerequisites --only wasm`.

- **X241c** `07ac4bb`: the failure `event not mended` is positioned at the program's call of the transput or layout routine
  during which the event arose, and its message names the position in the file ("... changes nothing of the file
  (page 1, line 1, character 5)"), on every engine (Foundation 3.8; X238's review, D2): it was positioned at the
  one line of the prelude that raises it. The lowering brackets every call outside the standard environment whose
  routine's mode reaches FILE, CHANNEL or FORMAT (print, read, write, printf and readf among them) with the
  origin of the transput, a word of the fiber the engines keep (three holes), and every formula whose operator's
  mode does; the prelude's own calls are not bracketed, so print's put has print's call; the innermost of nested
  calls (an event routine's, a format's routine's) counts, a call of a routine of the program's text is not
  bracketed (its own calls are), and a clause whose labels a jump out of such a call reaches (from a routine text,
  a format's unit or a mode's bound) sets the origin back there. The setters of routines a file keeps take the
  origin into the witness: X242's place of the setter's call is now the origin, its holes `setter at` and `setter
  taken` are gone, and a setter called through a routine variable is named too.
  Other failures raised in the prelude keep their positions. `tests/transput/fail_origin_*.a68`,
  `tests/repl/transput_origin.in`; the `.diag` of the 18 failure tests of the event are compared exactly now.
- **X241d** `bffccfd`: the lexer yields its row of tokens at its length. It yielded a trim of the row that doubles as it grows,
  and the bootstrap compiler copies a trim whole wherever it is handed on: where the standard prelude's tokens passed
  65 280 the row doubled to 130 816 and every compilation's front end asked 25 MB and 6 400 page faults more (17 %;
  toolcost-check, met by X241c's prelude). One copy at the end of the lexing now.
- **X241** `ace3331`: a line of a book in memory before the line of its logical end has its characters as its book bounds for
  a writer as for a reader: every such book is compressible, and the newline that leaves the line of the logical end
  shortens it to its characters (RR 10.3.1.6.aa, c, 10.3.1.5.e; a text read in has lines of their own lengths). A
  character behind them finds the line ended (the default newline of `put` takes it to the next line, a format
  calls the line-end routine and fails where it does not mend), a number wider than such a line is undefined, and
  `set` and `set char number` take no place further than the one behind it. Until X241 a writer had the room of
  the book in every line and wrote on behind them (X236's review, F3). `tests/transput/compressed_lines.a68`,
  `fail_compressed_value.a68`, `fail_set_compressed.a68`; `runs.a68`, `moods.a68` and
  `tests/run/transput_get_refile.a68` changed with the Report's pages beside them. The review of X241: `set` to a line
  more than one behind the last line of its page is undefined (RR 10.3.1.6.i: `F-transput`, "set beyond its page";
  any line was taken), and `newpage` at the logical end shortens the page also behind a text read in (RR
  10.3.1.6.d: the empty line behind its last newline stayed). Next pos asks the reader's characters only where
  the line takes none, a run asks the room once, and a line's length in memory is one routine, so that writing
  in the line of the logical end is faster than before (F7).
  `fail_set_page.a68`, `fail_set_page_rows.a68`, `fail_set_empty_line.a68`, `newpage_read_in.a68`. And `space`
  on an output stream before its logical end (behind `backspace` or `set char number`, also through `set char
  number` forward and a format's `k` and `x`) moves on over what stands there and writes nothing (RR 10.3.1.6.a,
  bb): the engines step forward in the line they hold (the hole `fforward`); it wrote a blank (X236's review, F4).
  A blank that `space` writes, at the logical end alone, moves the logical end and is no transfer of its own for
  D118's state.
  `tests/transput/stream_space.a68`, `fail_not_mended_space.a68`; `event_paths.a68` writes a character instead.
  The review of X241: `newpage` on a stream behind a step back to character 1 writes the newline before the form
  feed (RR 10.3.1.6.d: `cpos := lpos`; it wrote none); the line of an output stream is written out at the
  character that takes it beyond 64 KiB in bytes on every engine (the reference interpreter had no limit for the
  standard output and counted characters, the system layer tested behind each piece of 4 KiB); `fsize` of
  descriptor 0, 1 or 2 writes out the standard output's line on the reference interpreter too.
  `newpage_stream_back.a68`, `tests/run/outline_limit.a68`, `fail_outline_limit*.a68`, `fsize_std.a68`.
- **X235** `67186ab`: the engines that load a C library (the reference interpreters, `pa68i` and its sessions) and those that link
  it (`pa68nrun`, `pa68crun`) agree (X234's review, O1 to O4, all old): a library that needs one named after it, the
  C library's companions, a file under a library's name that is no shared object, a C symbol of no library (run up to
  its call by the reference engine, refused at the link by the compiled ones; in a routine nothing calls refused by
  the interactive engine alone) and the line for each. The system's linker now decides for every engine: a new helper,
  `pa68link`, links for the engines that load a small shared object whose table names the program's C symbols, with
  the same libraries (each as needed, in the order named) and no symbol left undefined, and a program for `pa68nc` and
  `pa68cc` behind the same link of the same table (so a symbol that only a program's own link defines,
  `__executable_start`, is refused by all); it tells what the linker refuses in one set of lines. The engines that
  load then load that object, so a symbol two libraries define, a script for the linker, an archive and the order of
  the libraries' constructors are the linked program's. The names the runtime exports
  (`rt/c/pa68ffinames.h`, generated, weak exports included) go to no linker and are taken from the engine alone; a
  thread-local object is refused by every engine (it has no single address); the run wrappers refuse `-lNAME`. The
  addresses are looked up in the object's own dependency order, so a library's definition comes before the engine's
  own exports, as in a linked program (deep binding was tried: a library then reads `environ` as NULL); the
  interactive engines call the holes' functions through stubs of those addresses (hidden members, versions); a
  session's later objects are linked with the earlier ones (an archive's member is linked once); the objects bind
  their own definitions (`-Bsymbolic`: members compiled `-fPIE`) and find a library's dependencies in the `-L`
  directories. A compiled program's link asks the engines' question beside it, so a symbol only a program's own link
  defines (`__executable_start`) is refused everywhere, and so is a hole onto a C object given to `pa68nc` or `pa68cc`.
  Names of 4096 characters or more are `E-FFI-9` and `E-FFI-10`, `-L ""` is refused. The third review's round: an
  archive member's hidden function and a preloaded library's function keep their binding on every engine, every name
  of a datum the engine copies is the copy, the interactive engines take a C object's address from the table as they
  take a function's, the object's own table has names no C library can define, a library that
  needs a name of PA/68's runtime (a plug-in) is refused everywhere with the name, a C object counts for the question by
  its symbols alone, a member that is no position-independent code is told to be compiled `-fPIC`, a hole onto the
  emitters' own symbols is `E-FFI-17`, the session's descriptors are closed in a program's children and a linker out
  of them says so, and a library's dependency that its own run path misses is named by the engines' object where the
  run wrappers find it. Tests `tests/ffi/libs` (`tests/tools/libs-check.py`, every engine at one and four workers),
  transcripts `tests/ffi/sessions/link_*`.
- **X242e** `5f9914d`: the repairs of X242's review.  printf, writef and readf name the program's call, not the putf or getf
  inside the prelude (`setter at` is written only in units outside the standard environment); a jump to fin, or a stop
  that revokes, forgets every call of a kept routine made before it (a later failure in a postlude names the routine
  text); the compiled engines forget the calls a jump leaves also where it goes to a static frame (the program's
  outermost, a module invoked once) and where a constituent jumps out of a call of the user task's, as the reference
  engines did (they disagreed, and a loop of such jumps cost in proportion to the square of its turns); a jump to fin
  inside a postlude begins the revocation anew, so a routine over the postlude's clause it leaves is `F-scope` where a
  file calls it.  Tests `tests/run/fail_jump_set_{printf,writef,readf,putf}.a68`, `fail_{fin,stop}_kept_event.a68`,
  `fail_kept_left_{static,par,par_proc}.a68`, `fail_fin_nested.a68`; the cost check `tests/tools/keptcost-check.py`.

- **X242d** `0ee561a`: the owner's D127 for the jumps of X242b and X242c that fail: the failure is raised before anything is left
  (no clause of either constituent, no frame, bracket or watched frame given up first: it is the jumping constituent's,
  on its path), and its message names where the routine the jump stands in was set: "the routine set at POS", the call
  of the setter (`on value error` and the six others, or the `putf`, `getf`, `printf`, `writef`, `readf` that associated
  the format) where the jump is made within a call of a routine a file keeps; "the routine at POS", the routine text,
  elsewhere (a durable callback, a routine a module holds, a setter called through a routine variable).  The origin
  position stays the jump's.  The lowering writes the hole `setter at` before such calls, the prelude keeps the place in
  the routine's witness and brackets the calls of kept routines (`kept call`, `kept done`).  Tests
  `tests/run/fail_jump_set_*.a68` (each setter), `tests/mod/fail_fin_par_hook.a68` (the order),
  `tests/ffi/fail_par_jump_callback.a68`.

- **X242c** `ed4560c`: a jump from a constituent of a parallel clause to a label of a clause that another constituent elaborates
  (an event routine set in the one, which waits, and called by the other's transput) ended the program by SIGILL
  natively and through C, status -4 on the interactive engine, and `F-implementation` without a position on the
  reference engines (X237's review, r45).  RR 5.4.4.2 terminates the other constituent's series and gives the jump no
  end in the jumping one: now it fails with F-scope at the jump, on the jumping constituent's path, on every engine
  (decision D127: the owner agreed with the orchestrator's option, X215d's rule for a jump whose target belongs to
  another task).  Jumps out of the clause and within a constituent are unchanged.  Beside it (old): a constituent of a
  parallel clause inside a callback that a thread the program does not know asked for, whose jump leaves the callback,
  went on natively and through C and ended the interactive engine by a signal, where the reference engines fail with
  X215d's F-scope; the compiled engines fail so too now.  Tests `tests/run/fail_par_jump_*.a68`, `par_jump_out_event.a68`,
  `par_jump_own.a68`, `tests/ffi/fail_served_par_jump.a68`.

- **X242b** `4cf7f3b`: a jump to `fin`, or a stop that revokes, terminates the elaboration of the whole particular program (`fin`
  is a label of the standard environment, D70; RR 5.4.4.2), and the postludes pending are elaborated behind it.  They
  ran as if the program still lived: a postlude's transput called an event routine over a clause the jump had left,
  which jumped back into the program and ran it on (X237's review, r03, r03b, r04), and a constituent the jump had
  terminated ran again where a postlude halted.  Now the prelude's `pa68_fin` tells the engine that the revocation
  begins and which environs the modules not yet revoked have; while it runs, every other environ of the particular
  program has ended: a routine a file calls over one fails with F-scope at the call (D74, D76; durable callbacks too),
  a jump into one fails with F-scope at the jump (its clause is no longer being elaborated), and only the revoking
  constituent and those made since run (a deadlock names those).  Storage is not given back: a module on the stack
  needs its frame and the frames around it, and a name a module holds is still read.  The normal end and a stop that
  does not revoke are unchanged.  Tests `tests/mod/fail_fin_*.a68`, `fail_stop_revokes_event.a68`,
  `fail_revoked_module_end.a68`, `fin_kept.a68`, `fin_par_postlude.a68`, `tests/ffi/fail_fin_durable.a68`,
  `fail_fin_in_callback.a68`, `tests/repl/fin_session_*.in`.

- **X242a** `856063a`: a deadlock that a callback brings about while the user task waits at a `DOWN` outside every parallel clause
  (the callback, called by a thread of the C library, releases the last durable callback) was reported by the compiled
  engines as a parallel clause's, with no origin position and on the callback's task path, where the reference engines
  name the user task's `DOWN` in task main (X238's defect D1: the failure outcomes were not equivalent, Foundation
  5.11.1).  The compiled runtime reports the user task's `DOWN` first now, as the reference engines do;
  `tests/ffi/fail_deadlock_released_waiting.a68` runs on every engine and configuration of `check-testlists`.

## 2026-12-21

- **X240** `b2fa571`: the program of `tests/tools/heapcost-check.py` with many workers (512 bodies at 128 workers) failed three
  validations of the day beside other heavy runs (33 to 51 MB against its bound of 30) and passed alone.  It read the
  system's count of the process's largest resident set (`wait4`), which the system keeps per processor and reads
  without what has not been carried over yet: short by megabytes with many threads, or with one thread that moves, the
  more the quieter the machine (the program read 11 to 45 MB where it had 55 to 67 MB).  The collector now counts the
  resident pages of its arenas itself (`PA68_GC=resident`, `mincore`), exactly where it gives back with the world
  stopped; a count that follows the collector alone is had at its interface: `tests/native/workers.c`, 128 threads that
  make blocks of every class in five steps around collections at a barrier (made, every second one dropped, made
  again from the lists; two classes dropped whole; a new class on the used granules and ranges of carved spans), the
  pages under the blocks worked out from their addresses and the count held to them page for page, which no number of
  processors and no order of the threads changes.  It catches huge pages in the arenas, a span or a thread's range
  written when it is taken (fresh, on a used granule or the rest of a carved span), what a thread pays for written when
  it pays (the first payment or a later one), and a cache that keeps more of its class's free list at a refill than a
  refill takes or a list cut wrong, alone, confined to one processor or beside a full machine.
  `tests/native/resident.c` proves the count first (four arenas, the giving back of a collection and of the owe rule,
  collections and a rise after a giving back, sixteen threads and the report's last look).  The program of 128 workers
  stays, bounded at 100000 KiB, above what any schedule gives a correct build (at most about 90 MiB handed out at
  once; its count follows how many bodies are in flight at a collection: 45 to 55 MB beside 128 spinners, 26 to 35
  confined to few processors) and below what it writes when nothing is collected (121 to 122 MB), and by a floor.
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
