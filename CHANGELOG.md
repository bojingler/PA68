# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2026-11-28

- **X157**: what the catalogue of the diagnostic codes found, settled before the codes are frozen. `E-MODE-113` has
  one meaning (a balance in a meek or firm position), `E-MODE-146` the other (a declaration without a declarer whose
  mode depends on itself, which a program reaches); `E-MODE-1` and `E-EFF-8` are told at the declarer; `E-SYN-27`
  says when the word is an operator; `E-MODE-119` and `E-IR-3` are no longer said behind an error of the front end.
  The statuses follow spec/observability.md O-3.4: a fault of the IR verifier is `E-IR-1` and 70, the dumping tools
  and the neutralizer end with 3 for a refused text and 2 for a file they cannot read or write. Every code that a
  program can reach has a test (twenty programs, two lines of the Makefile); eight guards no program reaches are
  marked so in the catalogue. Manifest 7 says that a real or complex division by zero is `division by zero` (D95).
- **X162**: an unknown pragmat is told (decision D96, manifest 4.4). The tools read four pragmats (`check`, `link`,
  `real exceptions`, `stop: revoke`); any other was passed over without a word, and is now passed over with the
  warning `W-pragmat`, so that a program written for another implementation still compiles (the MC Test Set's
  `PR page PR` among them); for `PR profile ... PR` the warning names `--report`.
- **X161**: the primary of a call before its actual parameters (decision D94, manifest 6 S4). Every engine elaborated the
  parameters first; now the lowering puts the primary first, so a routine variable that a parameter assigns, a call or
  a clause as the primary, a deprocedured identifier and a slice's subscript come before the parameters' effects, and
  an identifier applied before its declaration fails before them, with and without the optimiser. A call of a
  declared routine, whose place cannot be told, keeps its text; a call loop costs the same.
- **X156**: `VEC` as `HEAP` (decisions D87 to D90, `spec/vec.md`). `VEC` is a reserved word of the extended profile and
  a generator wherever `HEAP` is one, with the heap's scope and meaning on every engine; the compiler numbers a unit's
  vector generators as their sites (`pa68ir` shows `vec site k`) for the layer of devices to come. `W-vec` says where
  no part of the value could lie with a device. A reserved word of the extensions declared as a mode, an operator or
  a priority is `E-SYN-53`, a word of the module facility `E-MOD-1` (it was `E-SYN-14` with a cascade), both naming
  `--report`. The neutralizer writes `HEAP` for GNU Algol 68. Tests that named a mode `Vec` name it `Arr`.
- **X163**: POINT stropping for every tool (decision D97). `--point` reads the program with its bold words behind a
  point (`.BEGIN`) and its tags in either case, beside `--report`, on every tool (the lexer's dump alone took it);
  `pa68neutralize --point` writes such a text in upper stropping for GNU Algol 68. `--point` with `--supper` is
  refused, a session refuses `--point` as it refuses `--report`.
- **X155**: the Report profile. Every tool takes `--report` and reads the program in the Report profile (Foundation
  §0.3, decision D88): no bold word is reserved beyond the Report's, so the words of the extensions and of the module
  facility may be declared as mode indications and operators (the units of the standard environment and the modules
  given or found are read as before). The compiler records the profile at the head of its text; a session refuses the
  switch (its inputs are modules of the session); the MC Test Set and GCC's `structure-display-5.a68` are read in
  the profile. The version is `0.3.0-dev`.
- **Public** `5c84061`: the repository is public (the owner, 2026-11-28). `CONTRIBUTING.md` says how to report a problem and
  propose a change, and what a change brings with it: tests, the house style, the documents beside the code, and only
  work that may be published under the MIT licence. `main` is protected on GitHub: a pull request with an approving
  review, a linear history, no force push, no deletion.
- **0.2.0** `8d2b8c8`: release `0.2.0` (`pa68_version` in `src/sysio/sysio.a68`): the changes V12, M2e, X151, X152, X154 and
  X153 below, which close the limits that `0.1.0` named and write the language's scope down (`spec/conformance.md`).
  Made from a commit that passed the whole matrix (`make nightly`); this commit changes the number and the documents
  only. Tagged `v0.2.0`; the release on GitHub is prepared as a draft.
- **X153** `3a92bce`: the foreign interface's lowering, and a failure that names the identifier.  A C function marked `BLOCKING`
  that writes into a row value it was given faulted natively where the value was a denotation: the hole `blocking
  begin` now makes the copies of the call's row values before its own call, and `blocking end` gives them back behind
  its call, so only the call stands in the bracket (through C the copy had been made inside it).  Which call lends
  the whole row behind the name of an element is one decision: the lowering's mark `lend-row`, written for every
  element mode and naming its argument, which the reference engine reads, so `pa68run --opt` lends one element
  behind an identity the optimiser put in place, as the plain engine does.  `F-undefined-value` of an application
  before its declaration names the identifier or the operator, on every engine.  An assignation to an object of
  C's whose destination is written as the object's identifier or a selection from it leaves zeros in the object's
  bytes that are no value (D72 as the owner decided it): the instruction `c-clean`, decided at compile time; a name
  of the object that travels is an ordinary store.  What a C function writes into a row value is lost on every engine
  also where the value is the program's own (an identity of a variable's value, a parameter, a variable's value the
  optimiser keeps in a slot: D83 made true); a copy is handed unless the value is fresh for the call (made for it, taken by nothing else, no label
  between: a value made once before a loop is copied at every turn).  Behind a call
  that was lent a whole row, every truth value of the row is 0 or 1 again (the named element alone was).  An
  identifier declared as a hole onto C and called before its declaration is elaborated fails (it went through).
  The IR verifier asks the name of the hole between a mark and its call.  D80 as the owner extended it: a module
  declared in a range and a mode whose bound is a routine of its own, applied before the declaration is elaborated,
  are warned where the compiler sees it and fail where they are applied, named, on every engine (the module
  generators' models know it; a test of M2d that accessed modules before their definitions accesses them behind).

## 2026-11-27

- **M2e** `b1a1daa`: modules on the stack and bodies in the lowering.  A module whose storage is laid out for the run has the
  scope of its invocation (Companion M 3.4 (5)): a name of it yielded out of the access clause is `F-scope`; the
  modules one clause invokes (its heads' included) share one age (LB 3.6.2.c), on the stack each stays newer than
  the one before (spec/modules.md 11).  A routine text over what the modules of its access clause declare has the
  scope of the newest invocation it applies where it may outlive the clause, and on the stack takes what it applies
  by value, so a module may keep it for its postlude; a mode of a module on the stack whose bound is a routine is
  handed to the clause that invokes it; `E-MOD-14` goes for an access clause in a format text or a bound behind a
  loop, a routine text, a label or a module's prelude.  A routine text in a format's unit is the child of the routine
  that owns what it applies (it faulted when kept: an old defect).  Bodies: a pure text that a unit of a `DPAR` or a
  `DPAR FOR` body only calls is no value (not frozen); such a body calls the routine bound of a mode declared outside
  it (`E-EFF-4` stays for `ASYNC` and pure texts); a unit of a `DPAR` that is itself a routine text yields the
  routine (`E-IR-5` is retired), one deprocedured there is a body.
- **X151** `969010a`: the files of the system layer. The compiled engines read a descriptor through a reader of the system layer
  (`pa68_sys_get`) that takes what is there when it is asked: a line from a named pipe, or from the standard input
  given by its name, is there when its newline is (every engine read such a pipe at its end only); it keeps a window of
  64 KiB, not the file (61 MB read by lines held 195 MB natively, now 19); an answer is its call's alone; the readers of
  one pipe share one window; what a reader holds ahead is given up where the program writes those bytes or makes the
  file anew (it gave the old bytes). A read that may wait, and the open of a named pipe, is a wait of the runtime.
  Bytes that are no UTF-8 are read by maximal subparts on every way of reading (a byte that began nothing took three
  more, a continuation byte alone made a null character). The reference interpreter's descriptors are its host's (no
  books: one file under two names, `/dev/zero`, named pipes written through, bytes for places and sizes, the system's
  limit). The GNU layer's `fopen` takes its flags with GNU Algol 68's values and meaning, where it opened every file for
  reading alone; a seek before the start is refused; the standard output's file and `/dev/stdin` keep MC28's and X76's
  rules. Tests: `files_anew`, `files_flags`, `files_devices`, `tests/native/reader_test.c`, `tests/tools/pipes-check.py`.
- **X154** `4cfc5f1`: a future that nobody gave a computation is a completed one (Foundation §2.13.6): `SKIP` in a `FUT` position
  and the initial content of a `FUT` name (a variable, `LOC`, `HEAP`, a field, an element) gave `AWAIT` a task record
  that is not there, a segmentation fault natively, through C and in the interactive engine, and `F-implementation`
  on the reference interpreter. `AWAIT` of such a future now yields at once the value `SKIP` gives its mode, the zero
  pattern of D16, on every engine (the native emitter through `pa_await_value_d`, the C emitter in place, the
  runtime's await and the reference interpreter's). `tests/run/future_skip.a68`: every shape, twice, voided, in a
  future, a `DPAR FOR` and a pure routine, inside a value whose scope the run checks; `tests/repl/future_skip`
  declares one in an input and awaits it in the next, on both sessions.
- **V12** `ccdb82e`: the generators of the checks. `tests/tools/mod-gen.py` makes, in two programs of five and by a second random
  stream that leaves the other programs as they were, module declarations in enquiry clauses and WHILE parts (whose
  parts and FROM part access them), routines of packets that access their own packet, and in the second kind
  operators with priorities that modules publicize; of every program it writes texts that must be refused (cycles
  `E-MOD-8`, clashes `E-MOD-3`, a module hidden by a mode, an operator or a priority `E-MOD-19`, an identifier not seen
  `E-ID-2`, a priority not publicized `E-SYN-30`). Against the 142 planted defects of the module slices the generators
  reach 96, those before reached 70.
  `tests/tools/mod-life.py` holds the 1484 lifetime programs of the reviews of M2c-2 and M2d-1 with their judge
  (`check-modlife`, `fuzz-modlife`, every one in the nightly). A harness runs a tool once more where the system's assembler refused the C compiler's text
  (`flake-check.py` in `check-limits`). The GNU profile has had no shape GNU's executables fault on since X137 (none
  of 1290 programs).
- **X152** `9858e3f`: a catalogue of the diagnostic codes, `doc/diagnostics.md`: every code a tool says (185 rows: 171 issued, 13
  never issued, 1 retired), its meaning, the pass or the engine that says it, a test that shows it, the statuses of
  the failures. `make check-codes` (`tests/tools/codes-check.py`, in the first half of the check, a text check of a
  second) holds it to the tree both ways: what the sources can write, what the goldens show, what the documents and
  the check tools name, which pass writes a code, and the statuses of the runtimes and of `doc/options.md`, which
  lacked the 72 of `F-deadlock`. What it found (a code with two meanings, two told at the wrong place, 45 issued
  codes no test shows) is in the roadmap. And a conformance statement, `spec/conformance.md`: every construct of the
  Foundation Specification, the Report, Companion M and Companion F as specified (72 rows), as the manifest
  chooses (34), implemented otherwise (14), not built (22) or excluded (3), and where a program meets it,
  each row tried on the four engines when it was written. Where a run disagreed with a document the row says what
  the run does (the order of a call, a real division by zero, unknown pragmats, `SKIP` as a future, which
  faults): the roadmap has them.
- **X149** `0057949`: an input of a session that is an expression shows its warnings. It is compiled first wrapped in `print`,
  quietly, and where that compilation is the one that runs nothing it found was shown (a conformity clause that
  misses a constituent, an application before its declaration: no warning of any kind). Now the warnings of the
  wrapped text are shown where it compiles; where it does not, the plain compilation says everything, as before.
  `tests/repl/warn_expr` on both session engines.
- **X148** `24a589a`: an integer of every size is read at both ends of its range, formatless and under a picture: the least
  value of a size (which has no positive counterpart) is read, a `LONG INT` or `LONG LONG INT` beyond the range of
  `INT` is read formatless (every integer was read as an `INT` there), and a value that the size cannot hold is the
  value error on every engine (a `SHORT` one, and an `INT` under a picture, was wrapped natively and an overflow
  of the reference engine's `SHORTEN`). The digits are taken on the negative side (`to_long` of `get`,
  `pa68_string_to_int`), the size is asked before a value is shortened (`pa68_holds`). Tests: `read_int_ends` and
  `read_int_ends_f` read the least and greatest value of each of the six sizes and one beyond either end.
- **X147** `67e2891`: the number of the work behind Alpha is `0.2.0-dev` (`pa68_version`): by the rule of the roadmap's
  paragraph on version numbers the second number rises with everything that changes what the tools accept, and
  `flush` (X145) is such a change, so the next release below `1.0.0` is `0.2.0`.
- **X146** `decffd0`: a write beyond the system's limit on the size of a file is a refusal the program is told of (D73), not
  its end by the signal that comes with it: under a plain `ulimit -f` a program of PA/68 ended at such a write with
  status 153 and no word, a compiler that PA/68 built among them. The system layer holds the signal back around its
  own writes where the size of a file is limited (asked once a process), as the tools of the bootstrap stage do: the
  write fails with "File too large" and the program fails with `F-transput` (the compiler that PA/68 built says
  `cannot write`). `fullout-check.py` and `cannotwrite-check.py` try it with the signal in force.
- **X145** `a9371ef`: `flush (f)`, an extension of the prelude (D77): what a program has written to a file goes where the file's
  text goes, as at its close, and the file stays open. For a stream the lines that the system layer holds back for
  it (X76) and its unfinished line, which is then not stepped back into; for a string's book the text handed to the
  string; for a book on the stand back channel its text written to its file. A write the system refuses fails at
  the flush (D73). One hole, `fflush`, on the three engines (`pa68_sys_flush_fd` of the system layer). Tests: the
  run tests `flush_book`, `fail_flush_backspace`, `fail_flush_backspace_out`, `fail_flush_closed` and
  `fail_flush_full`, and a case of `writes-check.py` in which an unfinished line comes while the program sleeps in a
  C function.
- **Alpha** `1183acb`: release `0.1.0` (`pa68_version` in `src/sysio/sysio.a68`), the first numbered state: what the tools accept
  is sound as far as we know (module soundness, X136 and X138; foreign soundness, X139; an application elaborated
  before its declaration, X140; the formats and event routines kept beyond their environs, X123 and X132; the
  standard environment's switch, X134), `make nightly` is the standing gate (X137; clean on the commit this one is
  made from), the tools install into a prefix (X135) and answer `--version`, and the skill for writing PA/68 is
  published with them (X133). Tagged `v0.1.0` (2026-11-27), with a release on GitHub prepared as a draft: the notes
  and a package of `make install` for x86-64 GNU/Linux. Behind the tag, `THIRD-PARTY-NOTICES` (installed beside
  `LICENSE`) names what builds contain of others' work: GCC's run-time libraries in the tools of the bootstrap stage,
  under the GCC Runtime Library Exception 3.1, and Rust's standard library in the runtime's system layer and so in
  every program PA/68 compiles, under the MIT License, with its notices.
- **X140** `b18e7c3`: an application elaborated before its declaration (D80, Alpha change III). The Report leaves its yield
  undefined (RR 4.8.2.b: the value accessed, if any), and the engines read zero for values, failed with a nil
  dereference for variables, and for routines failed on the reference engine and through C but ran natively and
  in the session (an operator alike). The effects pass finds the applications that may come first: candidates by the
  text (before the declaration in its serial clause, or in its own source), followed through the routines, operators
  and modules that phrases before the declaration mention, and the declarations a jump passes over. Where a phrase
  reaches one through calls the compiler warns (`W-before`); every declaration with such an application gets a mark
  that the lowering sets where its clause begins and behind the declaration, and the application tests it:
  `F-undefined-value` at that place on every engine, with and without `--opt`, in a loop's later turn too. A routine
  stored or handed on before a declaration that it applies is tested without a warning; mutual recursion and
  routines called after the declarations are not tested at all. The compiler's own sources draw no warning and no
  test (the interpreter fills its dispatch rows where the run begins).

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

## 2026-11-13

- **The MC Test Set as a check, and what its programs found** (MC0 `20a89fe`, MC1 `ffc1e87`, MC2 `546fd2d`, MC3 `f152844`
  `67e0654`, MC4 `bdd78d9`, MC5 `f64de6b`, MC6 `49724fa`, MC7 `9099e40` `934aeb7`, MC8 `a07ca18`, MC9 `5857616`, MC10
  `6565700` `5505acb`, MC11 `26cde40`, MC12 `6b1e6bd`, MC13 `2751498`, MC14 `1162035`, MC15 `6274c10`, MC16 `0afdf27`, MC17
  `8fc42bd`, MC18 `0d97b7e`, MC19 `90575c0`, MC20 `8b2d710`, MC21 `bc67b56`, MC22 `4cc4167`, MC23 `8ba9f09`, MC24
  `6d88968`, MC25 `460c25a`, MC26 `4342ba3`, MC27 `f66c946`): a table of what each of its 190 programs must come to, on
  every engine. Corrected on the way: the environ of a loop, and a jump where a value is required; parallel clauses in
  the reference interpreter; rows whose bounds lie far apart, flat rows, the bounds of row displays; unions (a set of
  constituents, `VOID`, well-formedness, united rows in transput); casts, the units of formats and bold words in format
  texts; `fixed`, the random numbers, files and `associate` as the Report has them; soft deproceduring; operators hidden
  by related ones, and the operand of `LWB` and `UPB` as a balance; an integral denotation with leading zeros through C;
  and the declarations, denotations and brief clauses that the Report does not produce are refused. The owner's
  decisions on what the set had left open.
- **Modules** (M2a `09a4055`, M2b `dd5213a`): Companion M, Draft 2: the module facility is Lindsey and Boom's; modules are
  seen through access clauses.
- **The checks** (V5 `220d41b`): every harness runs a tool once more when the tool itself has died, and says so.

## 2026-11-12

- **The foreign interface** (F1 `2ddecd2`, F2 `38a4cee`, F3 `baeeff3`, X52 `c6d9373`, V4 `a044996`, F4 `b5c3868`, X53 `be9b5c0`, F5 `80c7bf9`): a C function is called through a formal hole on every engine; libraries are named
  in a link pragmat and every scalar goes through a C hole; names and rows are lent for the call; structures by
  value, names of structures, `FOREIGN`; C objects as values and names. What the review found, generated calls of
  C functions as a check, and two defects of small structures as results in the native backend.
- **The library** (SL2 `8e58a98`, SL3 `4229fdb`, SL4 `48620da`): the texts made of texts (split, lines, words, join, replace, translate); the classes and
  the case of the characters for all of Unicode (CHARS); UTF-8 (ENCODINGS) and texts as C has them (CTEXTS).
- **Formats** (X48 `9fdbf49`, X49 `94e2477`, X50 `93da78b`): a format is assigned to a FORMAT variable, a dynamic replicator takes an enclosed clause, the
  routines of a format have the scope and the frame of its environ.
- **Pure routine texts and bounds** (X35 `7a0c15f`, X40 `fc1e4fe`, X42 `86eb41e`, X44 `6b0cc85`): the frozen environment of a pure routine text; one that is never a value
  stays a closure; a bound of a mode declaration that declares is a routine of its own; a mode declaration without
  an indication no longer ends the mode pass in a fault.
- **Limits** (V2 `ca09f27`, V3 `e79360c`, X43 `b1cf3e1`): a tool that recurses without an end fails by itself; a program that takes memory without an end
  is ended by the check that runs it; a stack or a heap that runs out is the failure resource exhaustion.
- **Corrections** (X41 `3fa18c9`, X45 `ed66d79`, X46 `8b3ca22`, X47 `fa46287`, X51 `f168191`): a DPAR FOR has a TO part and no WHILE part; a lone number given to a transput routine is
  printed as the number; the enclosed clause of an access clause stands in the position of the access clause; a
  real and an integral operand of I make a complex number; the session shows an input that begins with an earlier
  input's operator.

## 2026-11-09 to 2026-11-11

- **The editor package** (`57926a3`, `f95484f`): `language-algol-68`, a grammar for Atom, Pulsar and GitHub, written
  here and moved to a repository of its own.
- **Modules by name, the platform record** (X22 `f828281`, X23 `8d4b214`, X24 `78a26e4`): modules are found by their
  names on a search path (`spec/modules.md` §6); no routine of the emitter is called before its declaration, and the
  fixpoints compare the native text; the standard prelude holds the platform record.
- **The checks** (X38 `634b50b`, V1 `e405867`, X39 `0e5a39e`): a validation takes 9 minutes for 98: the IR dump no
  longer copies the symbol row for every instruction, the checks write nothing into the tree and run side by side;
  three old defects of sessions and held values.
- **Scopes and environs by the Report** (X29 `a32e53e`, X30 `782ce51`, X31 `d4ec26a`, X32 `fe20a5f`, X33 `bf32759`,
  X34 `d5a02b3`, X36 `e69af02`, X37 `470264c`): the environ of an enquiry encloses its choice clause; a routine has
  the scope and the frame of its necessary environ; the coercions of an enclosed clause are those of its yields; a
  routine variable in a void position is called; a future has the scope of what it holds; a declaration after a
  label is refused; NIL in a balance is the nil name of the clause's mode.
- **Soundness of the deterministic extensions** (X26 `53d072f`, X27 `59c6aae`, X28 `9b0d311`): the purity and capture
  rules hold for every unit but the standard environment, and for the bounds of modes elaborated inside a body; a
  routine that calls polls where it is entered.
- **The library begins** (SL1 `3dd4c36`): `KERNELS` and `TEXTS`, the searches of the C library's string functions on
  code points, over kernels that decide between one call in place and tasks.
- **What the parallel runtime costs** (X12 `9d10ca7`, X13 `0228192`, X14 `333f70a`, X15 `8193859`, X16 `09d6fac`
  `3bde4ab` `8237d5f`, X17 `0268dd4`, X18 `a49433b`, X19 `bf892ff`, X20 `57c1db0`, X21 `af6bf23`): a queue per worker,
  children run in index order, cancellation that reaches below a cancelled child (three defects of the pool closed
  over five reviews); the chunks of a `DPAR FOR` cut by measured cost and run as chunk routines; the long copy on
  several workers; large blocks mapped from the system; a row assigned from a name copied once; the leaves of the
  reduction written out; the real check in place; bare frames where no collection can come.
- **Conformance** (C2 `fae1c98`, CW `87946cc`, `BYTES` `44548eb`): a variable captured by a deterministic body is a
  value inside it; the warning `W-conformity`; `L BYTES` as the Report's structure in five lengths.
- **The style review** (X11 `b4c0007`, ST0 `6c97fe6`, ST1 `10c76fc`, ST2 `1ccc723`, ST3a `8013e1d`, ST3b `a5473a0`,
  ST4a `d9d59bd`, ST4b `2dbf18a`, ST4c `7e7608f`, ST5a `a3b36cf`, ST5d `0ae86c9`, ST5c `e1fa718`): eight bugs and
  eight recurring patterns of the sources against the house style: dispatch through rows, text emitted as pieces,
  the `DRIVER` module, the coercer's a priori mode as a union; every refactoring byte-identical in an A/B of two builds.

## Milestones, 2026-11-04 to 2026-11-09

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

The entries as they stood before the change log was split from the roadmap, with their measurements, are in
`ROADMAP.md` at commit `708bb61`.
