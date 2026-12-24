# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2026-12-24

- **X256c**: the interactive engine starts the C compiler, `readelf` and `objcopy` without a shell, so `TMPDIR` may name a
  directory with a blank, a quote, a semicolon or `$(...)`, which was run as a command; the wrappers and the link helper
  take such names too. A C symbol `main` in a hole is `E-FFI-17` on every engine (a linked program called itself, an
  interpreter crashed), no engine exports its `main`, and an input whose object cannot be built leaves nothing behind.
- **X256b**: a unit given to a session with `--standard` is treated as one given with `--prelude`, by both engines: elaborated
  before the first prompt, told once where it does not compile, and the session does not begin (status 2) where it fails
  or stops. The interpreting session left it to the first input, whose failure it seemed, told an error at every input
  and nothing without one.
- **X256a**: a program's C libraries find one another's functions and objects by one rule on every engine: the preloaded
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

- **V7d** `ce3a925`: the bodies of pure `DPAR FOR` loops run on CUDA's devices. The new module `NVPTX` writes every eligible body as
  PTX beside its OpenCL C text (`pa68ir --vec-texts` prints both), with the `.rn` form of every operation and the flag
  where the host's value is not a plain one; in managed memory the rows are read where they lie, with `cuda:copies` they
  are packed as for OpenCL. A text is compiled by the driver without waiting and loaded only while the device is idle,
  because a load was measured to wait for every kernel of the context; OpenCL's build waits too, and looks first now.
  A text of fifty statements costs a compilation a sixth of the storage it did, and `pa68ir --vec-texts` a fortieth.
  The texts are read by a checker of our own and by `ptxas`, computed by the driver's stand-in, which holds every
  access to the launch's places, and run on the device under `compute-sanitizer`.
- **X253** `0500cbf`: the checks that bound a cost say the same beside any load. Seven that timed a call, an element or a value
  count instructions now (`tests/tools/steps.py`: the processor stops behind every one), and two that timed the tools of
  the bootstrap stage count the basic blocks they pass (`make counted`), in a tenth and in half of the time.
  Co-execution is judged within each division, a session by the processor time of its threads, and a start's time
  against a C program that asks the system for as much. Where a round is beyond a bound a check makes all its further
  rounds and judges them together (`tests/tools/timed.py`). `NOT HAD name: why` is the line of a figure the machine did
  not give, and the nightly's report counts it.
- **X254** `dc48463`: the manifest, the companions M, F and V, the conformance statement and `spec/observability.md` say what is built:
  every row of the conformance statement is implemented, chosen by the manifest or excluded by name, `spec/modules.md` has
  no renaming on import, and their references name the chapters that `doc/` has now. `make check-docs` fails for a
  reference in them that leads nowhere, as it does in `doc/`; the Foundation Specification is not touched.
- **X248** `81ee9c4`: the interface of a module compiled apart says of every pure routine, and of every value that holds or yields
  one, whether the compiler checked it (`verified`: no function of C can be the value or be applied by it), checked it
  over something trusted (`verified-over-trusted`) or took a declaration at its word (`trusted`: a hole `NEST PURE C`, a
  second name of one, what a name holds or a routine handed over yields); the marks go on through modules (decision
  D131; `doc/foreign.md`, "Functions that are taken for pure"). An object and a program name the C functions their texts
  take for pure in the section `.pa68`. The format of an interface is 4: compile modules again; one whose key or digest
  was changed is `E-MOD-20`, where an assembler refused the program. `tests/sep/trust`, `trust_ways`, `trust_names`,
  `trust_joined`, `trust_many`, `trust_record`, `trust_standard`, and two texts in `lookupcost-check.py`. Two more hold
  what X252b repaired beside the places: a pure operator whose text the interface does not carry was a hole without a
  mode, and every program that accessed the module was refused (`E-FFI-1`; `ROWS` of the library, compiled for itself,
  was such a module): `tests/sep/pure_ops`, `pure_sources`.
- **X252e** `e594cba`: a program linked from modules compiled apart, of which one is compiled under other checks (`--check`) and
  has a routine put in place in another by `--opt`, held a gigabyte from its start and took a third of a second for it:
  its objects were noted in a table that only sessions read. `startcost-check.py` starts such a program and bounds the
  storage.
- **X252d** `a94260e`: a failure in a module compiled apart names its place also where the text that failed is another module's,
  or the standard environment's, and `--opt` has put it in place there: the message began with `?` (`?: error
  F-bounds`). So do a task's path and the report of the vector generators. A text among joined declarations is told
  where the source has it. `tests/sep/foreign_places`, `tests/sep/joined_places`; `publics-gen.py` compares the place.
- **X252c** `22b7191`: a yield is judged by the environ its call stands in, with `--opt` as without. The optimiser took away the
  bracket of a block, and put a routine in place in a loop, a conformity alternative or a clause with a label without
  one, where only the check of a yield observed it: a false `F-scope`. The same without the optimiser for a call
  directly in the enclosed clause of an access clause that declares nothing. The price is an age taken at every turn of
  a loop where such a routine is put in place: nothing to be seen natively, and through C up to 1.3 times in a loop that
  does nothing else. `tests/run/yields_in_place.a68`, `tests/mod/yield_in_access.a68`,
  `tests/mod/clause_yield_in_access.a68`, `tests/opt/yield_environs.a68`, `tests/ir/access_yield.a68`, and four that
  fail.
- **X252b** `7dd1b64`: what a module compiled apart publicizes. In a module compiled with `-c`, natively or through C, a comma
  followed by a new declaration, of the same kind or another, publicized or hidden (`PUB INT a = 1, PUB INT b = 2;`,
  `INT a = 1, REAL b = 2.5;`), shifted the places of all that stood behind it: an accessor read another value or called
  another routine of the module, without a word, or did not link. A comma behind which the list goes on (`PUB INT a = 1,
  b = 2;`) was right, and so were programs compiled from the sources. The places come from the module's tree now, by one
  rule for the writer and the reader of an interface; modules must be compiled again, which the compiler asks for (the
  interface's format is 3). Other causes had to do with values that are or hold routines. A module that a head accesses
  had no places in the object, so that a value of the wrong place could be read (a crash, a symbol the linker did not
  find) and a routine kept beyond its module was no `F-scope`; a value whose clause declares a routine of its own, an
  operator defined so, and a second name of a routine where only the accessor is optimised did not link. A program
  compiled apart now means what it means whole, its scope failures included: a routine over a module's declarations that
  a `HEAP` name kept, or a variable older than the module, was let through where the modules were compiled apart and the
  module's head accessed another one; that is `F-scope` now, as it always was compiled whole. Keep such a routine in a
  variable declared inside the access clause, or in one of the module's own. `E-IR-100` is a guard for a place that does
  not agree. Three modules that no accessor could use are taken: one that defines the operator `=` (publicized, it ended
  the compiler), one with a public routine that accesses a module its prelude declares, and one with a public routine
  that ends in a loop whose condition has a semicolon. `tests/sep/joined`, `tests/sep/text_sources`,
  `tests/sep/value_scopes`, and generated programs with a model (`tests/tools/publics-gen.py`, `make fuzz-publics`).
- **X252a** `c11a762`: a routine text or a format that a module makes over what another module declares has the scope of the
  newest module whose declarations it applies. A routine of a module that yields a text over its own declarations and an
  accessed module's failed with `F-scope` at its call, and a routine of the newer of two modules over the older one
  alone could not be kept by a variable of the older one, where each is invoked by an access clause of its own, the
  clause of a module's prelude included; on every engine, with and without the optimiser. Over several others it has the
  scope of the newest of them, in a module of a range too: that one may keep it. And one more failure: a module's
  routine over a variable of a clause of its own and over what an accessed module declares, yielded out of that clause,
  passed for as old as that module and read a variable whose clause had ended; that is `F-scope` now (declare the
  variable outside the clause). `tests/mod/scope_between.a68`, `scope_around.a68`, `scope_two_others.a68`,
  `scope_three_others.a68`, `scope_range_module.a68`, `scope_not_invoked.a68`, and eight that fail. A module given with
  `--prelude` that nothing invokes draws no `W-scope` any more for a variable of its own that it gives a routine of a
  module the program invokes.
- **X251e** `1db17bc`: **a program without `--gnu` that declares a dyadic `SET`, `CLEAR`, `TEST`, `FLOOR`, `ANDF`, `ORF`, `ANDTH`, `OREL`,
  `THEF` or `ELSF` now needs a `PRIO` for it**, as for any other word (`E-SYN-30`). These words of GNU Algol 68 had a priority in
  every program, which nothing said. With `--gnu` they have it still; a module and an input of a session declare theirs. A
  session takes a priority that a later input declares (it kept the first), and `MODE TEST` of an input is known in the next.
  The interface of a module compiled with `--gnu -c` is read in that dialect: such a module could be refused where it was used.
- **X251d** `417a9b6`: `SET`, `CLEAR` and `TEST` of `--gnu` are those of GNU Algol 68's manual: bit n is the n-th least significant,
  counted from 0, and outside the width the operand and `FALSE`. They counted from 1 at the other end. They are there for
  `SHORT SHORT SHORT BITS` too, and their priority is 7, as in GNU Algol 68.
- **X251c** `d0c7b68`: `L bits pack` of more truth values than the width is `F-bounds` under the bounds check, as the Report leaves it
  undefined, and the last `L bits width` of them without it. `long bits pack` keeps all 128: it kept 64, and natively the
  upper half of the value was what the storage held before. Programs that packed a longer row, as `bits_pack (LONG 16r1)`
  does, fail now: write `SHORTEN LONG 16r1`.
- **X251b** `8d1d126`: `bytes pack` of a text longer than the mode holds wrote behind its row where the bounds check was off (a
  segmentation fault natively), and `ELEM` of bytes read outside it. Both ask themselves now: `F-bounds` with the check,
  with words of their own, and without it the first `L bytes width` characters and the null character, on every engine.
- **X251a** `68b91c1`: `n ELEM b` with a place the bits have not (`0 ELEM b`, `70 ELEM b`) is `F-bounds` at the formula under the
  bounds check, on every engine and at every size: the Report writes it as a subscript (RR 10.2.3.8.k). It ended the
  reference interpreter of the first stage with its host's error and was `FALSE` elsewhere, which it still is where the
  check is off, now on every engine. Natively the operator is written in place: a constant place needs no test, and a
  loop over the bits of a word is a tenth and more faster than before; through C it takes up to a tenth longer.
- **X250f** `03a2fe3`: `get bin` gives every character that `put bin` put, in a book that is read in again too. In a file on the
  stand back channel or an associated string a byte 12 of a value was taken for the end of a page: a wrong value
  without a word (-1.0 for -2.0), or a failure. Such a book also keeps its characters when it is written a second time,
  and `put bin` replaces a 10 or a 12 where it stands. A line that the program ended between two values is passed with
  its event routine, the end of a stream has no character 10 that is not there, and `get bin` calls the routine for the
  logical end. A text with a page end and no newline before it is written back as it was read (a newline came before
  the form feed). On an output stream a byte 10 or 12 put over a character behind `backspace` is `F-transput`: the line
  ended there, and the file held another value. `tests/tools/bookops-check.py` holds binary transput to a model of the
  book.
- **X250e** `ddcee60`: the browser's engine reads what is no number from a binary file as no number (without the check `real`):
  the NaN that an operation of a `LONG REAL` makes had the bytes of the x87 format there, which are a number in
  another, and the program got 0.
- **X250d** `93a1971`: `get bin` reads every value of the two smallest reals: 256 to 448 of a `SHORT SHORT REAL` and 4 and 6 of a
  `SHORT SHORT SHORT REAL` ended the program with `F-real-exception`, because their bytes were taken for infinities.
  Without the check `real` an infinity of these sizes came back from a binary file as one, and comes back as no number.
- **X250c** `884811f`: what `put` and `putf` write of a bits value is read back. `get` lost the upper half of a `LONG BITS`
  without a word and took a blank or the end of a line before a truth value for an error; `putf` wrote digits of
  another number for a `LONG BITS` whose first bit is set, and for the least `LONG INT`; `getf` cut off digits that
  denote more bits than the size has, which is a value error now.
- **X250b** `5a536ee`: `get`, `read`, `getf` and `readf` take complex numbers of every size, alone, in rows and in structures,
  each part rounded once in the format of the size. A `LONG COMPL` or a `SHORT COMPL` was read as two reals, so the
  `I` that `put` writes between them was a character error, and a complex pattern was a value error for them. What was
  taken for them is refused now: a text of two reals without the mark, and two real pictures, or two `g`, for one
  number. As in the Report each part is given when it is read, and the second is read also where the first does not fit.
- **X250a** `e09d165`: a `SHORT SHORT REAL` and a `SHORT SHORT SHORT REAL` are read in their own formats, with and without a
  format text: they were read as `REAL` and shortened, so a text beside the middle of two values was rounded twice
  (`1.0625000000000000000000000001` was 1.0, now 1.125), and one beyond the largest value (`465`) ended the program with
  `F-real-exception` where the routine for value errors is called now.
- **X246** `d1a761f`: the documents of `doc/` are written anew for Beta 1: what a thing does, without history, measurements and
  names of changes, in sections by what a reader looks for. A long one is an overview with chapters in a directory of
  its name (`doc/cabi/`, `doc/libraries/`), and `doc/modules.md` is new. `doc/README.md` lists the documents by
  question. A new check, `make check-docs`, holds every reference to a document or a section of one in the whole
  repository, the rules the documents are written by, and their examples, which run on two engines. `make install` puts
  the directories of `doc/` in place too.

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
