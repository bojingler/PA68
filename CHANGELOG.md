# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2026-11-23

- **X144** `fb722d9`: a union written with one constituent (`UNION (INT)`) is `E-MODE-103` at its declarer, as one written with
  a mode twice is (RR 4.6.1.s: two modes at least); it was taken without a word. `tests/run/fail_union_single.a68`
  (a variable, a mode declaration, a parameter); behind an error of the parser, which may break a union into one
  constituent, nothing is said of it (`fail_union_broken.a68`, found by the A/B of the front end in a mutant). No
  program of ours or of the corpora wrote one.
- **X143** `938deec`: the run wrappers hand the words behind the program's file to the program. `pa68nrun` and `pa68crun`
  gave every word to the compiler, which refused a second operand, so a program compiled first got no arguments
  where `pa68run`, `pa68i` and `pa68jrun` handed them on (X93). They read switches before the file only now (a
  switch with a value takes the word behind it; the word behind a lone `--` is the file; a lone dash is a name), and
  `options-check.py` asks every engine to hand a program `one -o --help -L 'two words'` and holds the wrappers' list
  of the switches with a value to the compiler's table.
- **X142** `d226fb3`: the checks set by a pragmat (spec/observability.md O-4.1). `PR check LIST PR` sets the checks as
  `--check=LIST` does, read after the command line and holding for the whole compilation wherever it stands; a name
  that the switch does not take is `E-SYN-52`. Run tests in front of the program and inside it (every engine then
  agrees on an overflow that the compilers did not check and the interpreters did), and a session transcript.
- **X141** `46f4ebe`: the names of `--check` that switch nothing go (D78). `nil`, `scope`, `undefined`, `isolation` and
  `assert` were taken by `pa68c`, `pa68run` and `pa68i` and set fields of the check set that nothing read: what they
  name is checked always. A tool refuses them now as any name it does not know (status 2, "unknown check"); the
  check set is `bounds`, `overflow` and `real`, the help names the whole list, `options-check.py` asks every tool
  that takes the switch to refuse each of the five.
- **V11** `16885c7`: the check's first half shortened. The full-output check (`fullout-check.py`, X121) ran its 125 runs one
  after the other and the rows check (`rows-check.py`, X86) its 16 compilations: both go side by side now, each run
  in a directory of its own, the findings in the order they had (91 s to 7, 93 s to 69). `check-lib` moved into the
  second half: in a validation the first half took 12 minutes and the second 6.
- **X139** `e0bafcc`: foreign soundness, Alpha change IV (D83). What a C function writes into a value it was given is lost, on
  every engine: a row value whose elements are not the program's own (a denotation, which lies in storage that cannot
  be written, and what shares its storage) is handed to C as a copy by both compiled engines (`pa_x_c_own_row`, by
  X100's `c_ours`; the native engine faulted, and still does for a function marked BLOCKING, in the roadmap). And the
  truth values behind a name are made 1 after a call only where the function left a byte other than 0 or 1: the name
  of a C constant holding a truth value, given to a function that reads it, ended a compiled program. The specification
  says both (3.2) and shows a function that is meant to write (9). `tests/ffi/written.a68`.
- **X138** `d51d62c`: a jump into a module's prelude when the prelude is done fails with `F-scope` at the jump, on every engine.
  A routine of the prelude that jumps to a label of the prelude stays in scope while the invocation lives (the module's
  environ outlives the prelude), and the engines took a later jump three ways: the reference engine failed with
  `F-implementation`, the native engine and the session went back into the prelude, the C path aborted in the C
  library's check of `longjmp`. The lowering gives a module whose prelude holds a label a slot that says whether the
  prelude is running (both forms: elaborated once, and on the stack), and a jump from another routine to such a label
  tests it; the failure is `io_fail` of a class of its own, which no one had emitted.
- **X137** `a99c0f3`: a clean nightly, Alpha change V. The GNU profile of the generated programs makes no routine that yields a
  routine text: GNU Algol 68 calls such a text through a trampoline on its maker's stack after later calls have
  written over it, and every one of the 37 programs of 300 whose executable died by a signal in the nightly of
  2026-11-22 had one (the made routine is declared directly there, with the same draws: the other profiles keep their
  programs). `fuzz-check.py` writes its lines as they come and does not reduce a disagreement in which every engine
  agrees and an oracle alone died by a signal (the nightly's GNU lane had spent its two hours on that); `matrix.py`
  ends a step with its whole process group at its limit (it ended `make`, and the checker below ran on).
- **X136** `a4e310b`: module identification, the first half of Alpha change II. A mode indication, an operator or a priority
  declared in a range hides a module of the same bold word around that range (RR 7.1.1, 7.2.1; Companion M 2): an
  access clause there that names it is `E-MOD-19`, and the module's bold words are not revealed to it (by the nodes,
  `named_modules` and a row `hidden` of the module facts; by the tokens, `module_named`). It used to find the module
  outside. No access clause names `STANDARD` or `GA68` (`E-MOD-18`): a module of a program's named `Standard` in
  `standard.a68` was taken for the standard environment without a word, and the program then missed its declarations.
  `JIT`, which the compiler's own texts access, may be named and invokes nothing, as before.

## 2026-11-22

- **X135** `6f4c14a`: `make install PREFIX=DIR` puts the tools under `DIR/bin`, the runtime under `DIR/lib/pa68`, the standard
  environment and the library under `DIR/share/pa68`, the skill (D84) under `DIR/share/pa68/skills` and the documents
  under `DIR/share/doc/pa68`. The wrappers find the compiler beside their own file and the runtime from there (`../rt`
  in a build directory, `../lib/pa68` installed) and name no directory: a build directory or an installation may be
  moved or copied (a copied build used to link the original's runtime). `make check-install` installs into a scratch
  directory, moves the installation to a directory whose name goes beyond ASCII and runs the README's first program by
  every tool from there, with nothing of the build or the tree named or, under `strace`, opened.
- **X134** `3653598`: the standard environment has a switch of its own (D79). `--standard FILE` gives a unit of the standard
  environment in every tool that takes `--prelude`; where none is given, a tool takes the standard prelude of its
  installation from beside its own directory (`../share/pa68/prelude/standard.a68`, the program's file as the
  system names it; with `--gnu` the GNU names too), and a build directory has that layout (`make` links its
  `share/pa68` to the tree's `rt/prelude` and `rt/lib`), so `pa68nc hello.a68 -o hello` is a whole command line.
  The link refuses a unit that defines `STANDARD`, `GA68` or `JIT` and was not given so (`E-MOD-16`) and a unit
  given so that defines none (`E-MOD-17`): a packet of a user's under one of those names, given with `--prelude`,
  had been trusted as the standard environment (X74). Every command line of the repository, its check tools and
  its documents gives the standard environment so.
- **X132** `48ec11c`: a format kept by a file whose environ has ended fails with F-scope where the file calls one of its
  routines (D76: the rule of the event routines, D74; each routine judged by its own environ, the environ necessary
  for its unit, RR 10.3.4.1.2.c: the lowering gives every unit's routine that scope, the witnesses of X123 are taken
  a routine where the format is begun and asked where a replicator, a width or a format pattern is called); the
  build before called the routine over storage given back. The registry of watched frames is ordered by the frames'
  places on every stack: a recursion that writes under a format at every level is no longer quadratic. A value under
  a picture with a replicator costs what it did before X132; a recursion that writes under a format at every level
  too (the first form: 30 times as long at 64000 levels). `tests/run/format_scope_alive.a68`,
  `format_scope_own.a68`, `tests/run/fail_format_scope_*.a68`, `tests/scope/format_units.a68`,
  `tests/native/watch_order_test.c`, `tests/tools/watchcost-check.py`, `tests/repl/formatscope.in`.
- **X131** `4754110`: a value read under a picture is put together in a row of the reader, not by joining every character to a
  string, and the sets of characters a frame expects are given once, not put together for every character (RR
  10.3.5.2.b `indit string`). It saves a tenth of what a value read under a picture leaves behind; its time does not
  move beyond the noise. `tests/tools/getcost-check.py` reads under pictures;
  `tests/transput/format_read_blanks.a68`.
- **X127** `a783690`: a picture without a routine is staticized once for the text of its format and shared where it is met
  again (its text, where it ends and what routines it holds are kept for every text; a kept picture is never given
  back or written, a reader copies it where a collection adds an insertion); a picture with a routine is staticized
  whenever it is taken. A value written under a picture is 12 to 36 % faster natively, one read 9 to 18 %; one under
  a picture with a routine stays 4 to 9 % slower than before X130, which reads such a picture twice.
  `tests/transput/format_kept.a68`, `tests/tools/piccost-check.py`.
- **X130** `195c3d3`: a picture is taken before it is staticized, as the Report's `get next picture` moves the format past a
  picture and the collections it closes before `putf` and `getf` staticize it (RR 10.3.5.b): a routine of a picture
  that transputs under the same format takes the next picture, and so does the next value behind a jump out of it
  (both failed with "a format lacks the routine of a replicator"). A dry reading finds where the picture ends; where
  a routine stands in it, it is staticized again from what was taken. A transput under the format while a
  collection's replicator runs is undefined, as the Report's `forp` is `skip` there. The states of a file's format
  and its picture taken ahead are a record of their own: the mode of every transput routine spelled them in full in
  the native text's descriptors; the native compilation of a line asks 3.6 % less than before. A value under a
  picture with a routine costs 16 to 27 % more, as such a picture is read twice (X127 takes most of it back). The
  pictures a flush takes ahead are used in the order they were taken (a routine of the one taken that transputs
  under the same format takes another ahead: the second was written over the first, and values went under the wrong
  pictures); of a choice pattern only the chosen literal is staticized, its routines called where the value chooses
  it (RR 10.3.5.1.a, 10.3.5.2.a; every literal's were called with the picture). `tests/transput/format_cursor.a68`,
  `format_ahead.a68`, `format_choice_routines.a68`, `fail_format_head.a68`, `fail_format_head_jump.a68`.
- **X133** `8b0460b`: a skill for Claude sessions that write, review and run ALGOL 68 with PA/68 (decision D84), in the repository:
  `skills/pa68/SKILL.md` (compiling and running, a program's command line and status, where the language is
  written down, the diagnostics, what PA/68 fixes where the Report leaves a choice, the house style, the Report's
  idioms, the traps, what costs time and storage) and six reference files (the idioms and the traps with programs,
  the parallel extensions, modules and the library, calling C, transput and formats), brushed from the workspace's
  own skill for programs written with PA/68; `skills/README.md` says how to import it. `make check-skill`
  (`tests/tools/skill-check.py`) runs its 37 complete programs on the reference interpreter and natively
  against the output each shows, its 35 refused texts and 11 failing programs against the codes they
  name, its 7 blocks of command lines as they stand and its examples through the house style, after a
  self-test on texts made to fail.
- **X128** `b4cf2e8`: a value has no flexible row inside it: deflexing goes all the way through rows and structures (RR 4.7.1),
  so `FLEX [1 : 0] FLEX [1 : 0] INT a := b` takes a `[] [] INT b` (every element of `a` is a flexible name
  afterwards), a structure with a flexible field takes the value of the structure without `FLEX`, and `[] STRING`
  and `[] [] CHAR` are one mode for values (all were `E-MODE-110`). Some meanings change with it, as the Report
  has them (`spec/manifest.md` section 12): operators on the two forms, or on a name of one, are firmly related
  (`E-ID-7` in one range, `E-MOD-3` from two modules of one revelation, an inner one hides an outer one); a union
  of the two is of one mode (`E-MODE-103`), a name of the one beside the other is incestuous (`E-MODE-138`). A
  structure's C type is that of its deflexed mode. Beside it: the optimiser recursed without an end asking about
  a mode that is not well formed (`compares_bounds`), and the interpreting session lost a united value an earlier
  input kept once a later input brought a mode (a united value now names the run whose table numbers its mode).
  `tests/run/deflex_*.a68`, `fail_deflex_*.a68`, `tests/repl/kept_unions.in`.
- **X129** `8fc7137`: one place in a native frame for values that are never needed at once. The native emitter gave every value
  a place of its own; now a value's interval is found from the IR (walking back from every reader of its place over
  the routine's blocks; fields read inside a structure or through a base count as readers of it, the row of a fused
  slice lives while its element's address is read) and values whose closed intervals do not meet share a place of
  their class (a value that may point with its own mode only, plain values by size). The frame map and the prologue
  name each place once, the places that may point first: the stage-1 interpreter's frames 2.33 → 1.06 MB, the
  compiler's 2.62 → 0.97 MB; what their prologues clear in a run about halves; the interpreter 4 to 13 % faster on
  X101's programs, the compiler on itself 5 % natively and 11 % through C; X95's known price is gone where it was met.
  A value read in a loop that a jump back closes lives over the loop, behind its last reading in the block of the jump
  too, and in a block before its instruction that a jump forward over it and one back lead to; `tests/tools/a68gen.py`
  writes both loops. `tests/run/places_loops.a68`, `places_fields.a68`, `places_jumps.a68`, `places_own_loop.a68`,
  `places_jumps_body.a68`, `tests/gc/places_rows.a68`, `places_classes.a68`.
- **X126** `8ba0eae`: the formatted transput hands the record of its file on, as `put` and `get` do since X122 and X125; behind
  every place where the program's code runs it looks it up again, so a routine that gives the file another book
  is followed (the format went on in the old record, a later `putf` found none). The format-end routine may give
  the file another book whose format goes on (it was "the format is exhausted"); a character written under a
  format sets the write mood behind `check pos`, as the Report's `put char` does; `set char number` follows an event
  routine that gives the file another book. Reading under formats 5 to 11 % faster, writing 1 to 4 %.
  `tests/run/transput_getf_refile.a68`, `tests/tools/lookups-check.py`.
- **X125** `d129e94`: `get` looks the record of its file up once and hands it on, as `put` does since X122; behind a routine of
  the list, an event routine, the routine for character errors and the value-error routine it looks it up again,
  so that a routine that gives the file another book is read from (it was not: the old book went on being read).
  As the Report's `get` (RR 10.3.3.2.a): the moods before every item, a character read ahead given back before the
  value-error routine, the read mood set again behind the program's routines. Reading 0 to 15 % faster.
  `tests/run/transput_get_refile.a68`, `tests/tools/lookups-check.py`.
- **X124** `18f9297`: a `FILE` value copies its terminator and its event routines (decision D75, the owner's). A `FILE` holds
  the handle of a view, which names the record its copies share (the book, the moods, the position, the format) and
  holds the values the Report's structure has as plain fields (RR 10.3.1.3.a): `on line end (f2, p)` after
  `f2 := f1` changes `f2` alone, `reset (f1)` resets both. Opening gives a view with the defaults; a setter gives
  the name a copy of its view. The blank alignment of a format now asks D74's check (X123 had missed it).
  `tests/run/file_copies.a68`, `fail_file_*.a68`, `fail_event_blank.a68`.
- **X123** `eb6f076`: an event routine whose environ has ended fails where the file calls it (decision D74, the owner's: check
  at the call; the Report's letter would refuse `on logical file end (stand in, ...)` with a routine of the program).
  Where it is set, the engine takes a witness of the environ that holds the routine's storage (the ages of its frame
  and bracket) and asks it where the file calls it: F-scope `an event routine is called whose environ has ended`. The
  compiled engines keep a registry of the frames on a stack that event routines were set over (a frame leaves it where
  its routine returns, where a jump arrives above it, with its fiber) and read the ages of brackets in a head that is
  now the same in every frame (at 40; a first form chained the C frames and took twice the time of a recursion through
  C); the reference interpreter asks its activations. `tests/run/event_alive.a68`, `fail_event_*.a68`.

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
