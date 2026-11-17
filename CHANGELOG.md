# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2026-11-16

- **X72**: a loop is a range from its first symbol for the bold words. An access clause whose enclosed clause is a loop
  that begins with `FOR`, `FROM`, `BY` or `TO` revealed its modes, operators and priorities into the range around
  it: a mode of that range was taken inside the loop where the module's was meant, and the module's stayed behind.
- **X71**: a text that begins with `MODULE` and has no module indication behind it is told by the parser, and no tool
  ends behind that (the units' kinds were asked of a module without a name).
- **M2d-2** `c205857`: a module publicizes modules. `PUB MODULE Counter = DEF ... FED` in the prelude of a module: its accessors may
  access `Counter`, in an access clause and behind a head (`ACCESS PUB` hands it on), and every access clause of it
  invokes it anew inside the invocation of the outer module that the clause stands in.
- **V6** `af6daf3`: generated programs with modules are a check (`tests/tools/mod-gen.py`; `make check-modgen`, `make fuzz-mod`):
  the generator and the model of the facility that the review of M2d-1 wrote. Every engine is compared with what
  the model says a program prints, the reference interpreter too.
- **X70** `f067a9c`: a nonlocal jump gives back the data stack of the routines it leaves. Where the label's clause had no range
  of its own their storage stayed until an enclosing range ended, and a loop that was left by such a jump at every
  turn ended in `F-resource-exhaustion` in the compiled engines.
- **X69** `09697dc`: a formal hole with no language indication and no symbol behind `NEST` is told by the parser, and no tool
  ends behind that (the lowering looked the missing symbol up and ended with status 134).
- **M2d-1** `510085d`: a module is declared in any range. `MODULE Counter = DEF ... FED` among the declarations of a program,
  a routine, a loop or another module's prelude, with joined definitions; the indication is identified by the
  ranges (a module of a range hides a packet's, an access clause may stand before the declaration, one module
  of a range may call another in its head). Its text is elaborated in the environ of its declaration at every
  invocation and uses what the ranges around it declare: a module declared in a routine that calls itself is
  a module of every activation. A routine text with an access clause of such a module cannot leave the range
  that declares the module (`F-scope`). A cycle among heads is `E-MOD-8`; a module beside a mode or an
  operator of its bold word in one range is `E-SYN-39`; an access inside the text of the module it names is no
  cycle for the finder any more. Not yet: `PUB MODULE`, and a module declared at the prompt of a session
  (`E-MOD-15`).
- **X68** `2b49481`: only what a routine has in hand across a jump is kept apart, in programs compiled through C. X67 made
  every value register of a routine that a jump enters volatile, and a loop in such a routine (a program with an
  error exit out of a routine it calls) took nearly three times as long. A register is volatile now when it is
  assigned before a label that a jump comes to and used behind it, and no other; the check tool works the same
  rule out from the C text and compares both ways.
- **M2c-2** `4ab91ef`: an access clause invokes wherever it stands. A module was elaborated at most once in a program, and an
  access clause that would have invoked one in a routine, a loop, behind a label, in a module's text or a second
  time was refused (`E-MOD-14`). Now it invokes there, with storage of its own for every invocation (Companion M
  3.4 (4)): `PROC twice = INT: ACCESS COUNTER (bump; bump)` yields 2 at every call, a prelude and a postlude
  bracket every call, a recursion gives invocations inside one another, and a jump to `fin` revokes them all,
  the innermost first. Such a module is elaborated by a routine that hands its declarations to the enclosed
  clause, which is a routine too; a module that is invoked once around the program keeps its storage for the run
  and its direct calls. What a module on the stack declares has the scope of the invocation: a name or a
  routine of it that the clause would yield is `F-scope`, with a `W-scope` where the compiler sees it (3.4 (5)).
  No instruction and no engine changed. Still refused: in the text of a constituent of a parallel clause, of a
  format text and of a bound. An independent review found seven defects before the landing, all repaired
  here: the postludes pending are kept by the constituents of a parallel clause that take turns; a module
  takes what its own access clauses need, and a routine text with such a clause needs the invocation
  around it; a module invoked inside an invocation is invoked there; lifetimes between two invocations are
  checked in the run; the ordinary form of a program in an access clause keeps its pure texts.
- **X67** `d99f91f`: what a routine has in hand when a jump comes back into it, in programs compiled through C. A routine
  that a jump from a routine it called enters again comes back through `setjmp`, and its value registers were
  plain C variables: `INT x := BEGIN PROC hop = VOID: GOTO l; hop; l: 4 END` lost the name of `x` and ended
  in a fault. The registers of such a routine are volatile now; `tests/tools/held-check.py` reads the C text.
- **MC35** `3cfce13`: the ghost element of a flexible row. A value assigned to a name of a flexible row replaces the old one,
  and the Report assigns its elements to variants of some element of the old row, "possibly a ghost element"
  (RR 5.2.1.2.b, Case C; 2.1.3.4.c): where the elements are rows, they keep the bounds of the declarer, also
  while the row is empty. PA/68 replaced the row as a whole, so `FLEX [1 : 0] [1 : 3] CHAR lines; lines := "abcd"`
  was taken. Now a flexible row whose elements have bounds of their own (rows that are not flexible, or
  structures or flexible rows that hold one) has the place of one element also while it has none, the ghost: a
  generator gives it the declarer's bounds, the assignation to the name builds the new row from variants of it,
  element by element, and a wrong element is `F-bounds`. In the reference interpreter and in the runtime of the compiled
  engines (`doc/cabi.md`, "Storage"); strings and rows of strings are assigned as before, and without the bounds
  check nothing changes. An independent review found two things, corrected here: with `--opt` a flexible row that
  is only assigned and handed on as a whole became a slot and nothing was compared (the rule is one routine
  now, `compares_bounds`, which the optimiser asks too); and a refused assignation left the name changed in the
  reference interpreter, not in the compiled engines (a session showed it: the name stays as it was on both).
  A row display with `SKIP` as an element is refused for a flexible name as it is for a fixed one. The test
  set's flex04 fails as it says; the four marks left in its table are limits of single engines (the
  first-stage reference engine on four programs, the JIT on one).
- **MC34** `3658ae3`: the environ of parameters, operands and bounds. The Report elaborates the actual parameters of a call
  and the operands of a formula in an environ established around that of the call, and requires that what the
  call yields is not newer than the environ around (RR 5.4.3.2.a, 5.4.2.2); the bound of a mode declaration is
  elaborated in an environ around that of the declaration (4.6.2.a). A name that a local generator makes there
  was local to the range the call stood in, so `note (keep := LOC INT := 1)` kept a name beyond the call and
  nothing was noticed. Now a call or a formula whose parameters or operands generate locally has its environ
  (entered behind the primary and before them, left behind the call: the storage is given back at every call),
  a bound with a local generator is a routine of its own, and keeping such a name is `F-scope`, with a `W-scope`
  where the compiler sees it. The test set's scop06 and scop07 fail as they say. An independent review found
  four things, all corrected here: the primary of a call was elaborated inside the parameters' environ; a local
  generator in a bound of a heap generator and in the primary of a call inside a parameter was not seen;
  `associate (f, LOC ...)` kept a name of storage given back and ended in a fault, so `associate` now checks the
  scope of the name the file keeps (`F-scope`); and, an old defect beside it, a bound elaborated in place that
  holds a generator with bounds of its own took those bounds from the first application of the mode
  (`MODE Span = [1 : upper (HEAP [1 : width] INT)] INT` gave the first width again, and an IR fault in another
  routine). The planted defects found one more: the yield of a call was judged as its coercions leave it, so a
  name that is yielded and dereferenced at once was let go and read behind the call, from storage given back
  (`[] STRING t = pass (LOC [1 : 3] STRING := ...)` printed blanks under the collector's stress mode; with a
  routine that yields a name of its own frame this was an old defect). The yield is judged as it is yielded
  now (the Report requires it of the yield), and Algol 68 Genie reports the two old cases as we do. Three programs
  of GNU Algol 68's test suite fail by that rule (`ASSERT ((LOC INT +:= 12) = 12)`: a formula that yields the name
  its operand generated; the MC Test Set calls the shape a scope error) and stand in the run allow-lists;
  `spec/manifest.md` section 7 says what PA/68 does. A mode whose bound generates locally, declared outside a
  deterministic body and applied inside, is refused as the other bounds that are routines (`E-EFF-4`). 240
  programs of the reviewer's generator on the final text and 37 planted defects, all caught (13 were missed at
  the first run); the generator of the repository writes the new shapes. Listed: the scope of an event routine
  given to a file; the assembler's refusal as a tool's failure; the GNU profile of the generated programs.

## 2026-11-15

- **MC33** `41befa5`: a name of a flexible row is rowed. The Report rows a name of a flexible row as it rows any name, and
  the name that is built is a transient one (RR 6.6.1.a with 5.3.1.1.b): so `(t | s | two) := "xyz"` with a
  string `s` and a `[1 : 1, 1 : 3] CHAR two` is legal, the string standing in the clause as a row of one more
  dimension over its own elements, and `REF [, ] CHAR m = s` is not. The coercer had no such rowing ("the
  alternatives cannot be balanced"); the engines needed nothing. The test set's flex02 runs and writes what it
  says; Algol 68 Genie refuses it. And the name that rowing builds is never one of a flexible row:
  `REF STRING r = c` for a character variable `c` was taken (by Genie too) and is refused.
- **MC32** `9c84492`: a transient name is not kept. The name of an element or of a part of a flexible row has a mode of its
  own in the Report, transient reference to MODE, which no declarer specifies: it can be dereferenced, assigned
  to, sliced and selected from where it stands, and nothing else. The compiler took such names everywhere; now
  it refuses one that is ascribed, assigned, passed as a parameter or an operand (`a[i] +:= 1` for a flexible
  `a`), yielded, united (`read (a[i])`), put into a display, or compared (`E-MODE-145`, the static check the
  Foundation asks for in 2.2). A clause one of whose alternatives is transient yields a transient name
  (RR 3.2.1.g), so `(b | x | a[i]) := 1` stays legal; a name that an element *holds* is no transient name. The
  test set's flex03 has all its mistakes reported and flex02's legal balances are taken; GNU Algol 68's error
  program for the rule is refused. The compiler's own sources, the prelude and the libraries keep no such name;
  one test of ours did (a trim of a string lent to a C function). Algol 68 Genie refuses the same uses but
  three (a field of an element, twice, and the comparison).
- **X66** `99cc751`: a routine gives its file another format while one is being read. An `on page end` routine that writes a
  page head with `putf`, called while the first insertion of a collection was performed, ended in `a collection
  of the format is not closed`; the clause of a replicator that printed under a format of its own had the text
  of its picture written over while the picture was read. The Report makes a new format at every association
  (10.3.5.k) and its routines go on with what they hold (10.3.5.b, j): now the reader of the prelude does. A
  picture that has been taken is finished, with the second insertions of the collections it ends; the next
  picture is of the new format; a routine that gives the file another format while a collection is entered is
  the failure the Report's `undefined` is there. A collection's replicator is called before its first insertion
  is performed, as the Report has it (a replicator that writes was seen behind the insertion). Nine hand cases
  with outputs worked out from the Report's routines; 3000 generated programs move only where one of these
  shapes is. Listed: a routine of a picture that transputs under the same format.
- **X65** `91e561d`: the text of a format is checked when the program is compiled. Nothing of the syntax of RR 10.3.4 was
  checked, so a text the Report does not allow was met when the format was read: as a failure, as another
  picture, as a search without an end, or not at all (`$ "ab" "cd" $` wrote `ab"cd`). The parser now checks a
  text it has read, pattern by pattern and frame by frame, and says the first mistake where it stands, with its
  rule: `E-SYN-46` (two patterns in a picture, a missing comma), `E-SYN-47` (a literal behind a literal),
  `E-SYN-48` (how a frame is formed), `E-SYN-49` (the moulds of a pattern), `E-SYN-50` (choice, format and
  general patterns, replicators). What the letter allows is taken: empty pictures, a collection without a
  replicator, an insertion before any frame. Of 9000 edited texts Algol 68 Genie and the checker agree on 7963;
  where they differ, the Report's rule is with the checker each time (Genie takes pictures without commas and
  refuses empty ones). No program of the corpora or of the MC Test Set is touched; three of our own test texts
  had such mistakes. 88 planted defects are caught. Listed: a routine that gives its file another format
  in the middle of one.
- **X64** `c58a993`: four formats that were read wrongly, or for ever. All four were found by the generated programs that
  compared X62 and X63 with the build before, and are older than both. A collection that is repeated no times
  did not pass over the routines of the replicators and patterns inside it, so the pictures behind it took the
  wrong ones: `$ 0 (n (5) d), n (2) d $` wrote `00007`. A format pattern that was the last picture of the format
  of a format pattern took its format from the invoking format: itself again, without an end. A format with no
  picture at all for a value was searched for one without an end, and so was a format with a character that
  begins no picture (`$ s3d $`, which the compiler does not refuse); on the reference engine the last took
  434 GB in two minutes. The first two are read as the Report has them now (240 generated formats agree with
  Algol 68 Genie, 187 of them did not), the other two are the failure `F-transput`. Listed: the compiler checks
  nothing of a format's syntax; two literals side by side are written as one with a quote in it.
- **X63** `92d0661`: a value under a picture makes no storage of its own. It was not the editing that cost: every value made
  three pictures anew, every literal a string, every format that was associated the state it is read in, and the
  text of the value was put together from strings: 8.5 KB and 12 µs for a real under `$+d.16d e+3d l$`, 4.8 KB
  for `printf (($l$))` with no value at all. Now the pictures are taken from spare ones and given back, their
  rows and those of a format's state are fixed rows that grow by doubling and stay, a literal is characters in
  the store of its picture, and the text of a value is written once: 0.8 KB and 6.5 µs, 0.2 KB and 3.9 µs for an
  integer under a format given once. What is left is the row of the call's values and the digits of `float`.
  No text moved: 9000 generated programs with every pattern, insertion, collection and event routine write and
  leave the same on the build before and after. The format code keeps no name of an element of a flexible row
  any more (nine did). Listed: the text of a picture is read again for every value.
- **X62** `9f56335`: characters are written in runs. The prelude wrote a string as the Report's text has it, a character
  at a time with `next pos` before each, and gave each to the system as a row of one character: a line of 24
  characters took 7 µs and left a kilobyte behind in a program compiled through C. Now as many characters are
  written at once as the line takes, where nothing is asked at any of them; elsewhere a character is asked for
  by itself as before. A string of 24 characters with its newline takes 0.9 µs and leaves 0.2 KB, an integer
  1.1 µs (2.8) and 0.3 KB, a real 2.0 µs (3.9) and 0.5 KB. A line of a book in memory grows by doubling: 20 000
  characters put into one, one by one, took 0.6 s and 4.6 GB. No text moved: 4500 generated programs that write
  to every kind of book, with event routines of every kind, leave the same on the build before and after; a
  check bounds time and storage. Listed: what a call still leaves, a system call a line, reading.
- **X61** `c50f1fb`: the record of a file stays where it is. The table of files held the records themselves and copied them
  when it grew, with the ninth file a program opens. A transput routine that was working on a file at that
  moment (the file was opened by a routine of its list, by an event routine or by the unit of a replicator) went
  on with the copy that was left behind, and the format of its file lost its place: `printf (($ d, x d, x d l $,
  1, open more files, 2)); printf (3)` wrote the 3 under a picture that had been used, and no newline. The table
  is a row of names now. Found by asking what holds the name of a record across a call of the program's.
- **X60** `2b14fd7`: `fixed` and `float` write their text once. They put it together from a dozen strings a call (the digits
  cut, rounded, padded, split and joined again), which was most of what a call cost once its digits were made in
  place. How the digits round is now found without a copy of them, and the text is written into a row of its
  length: a `REAL` near one takes 0.8 µs instead of 2.6 and leaves 0.3 KB instead of 4 KB in a program compiled
  through C; `print` of 200 000 reals takes 0.6 s and 0.26 GB there (3.9 s and 4.7 GB two slices ago). No text
  moved: the generated check now also compares calls in any width, with any number of places, with the Report's
  text worked out in rational arithmetic. Listed: a real under a picture, whose editor still works with strings.
- **X59** `0be7775`: the conversions between reals and their texts work in place. Every step of their exact arithmetic made
  its number anew, and `fixed` and `float` made every digit of a real whatever was asked: a `REAL` near one cost
  13 µs and left 22 KB behind in a program compiled through C (which gives nothing back), one near 1e-300 half a
  millisecond and 1.5 MB, a `LONG REAL` near 1e-4900 a fifth of a second and 316 MB; reading `1e-400000` took two
  minutes and 64 GiB. Now a conversion works on rows that are its local storage, the digits behind the point are
  made only as far as they are asked for, and a text whose exponent alone decides is answered at once: 2.6 µs and
  4 KB, 12 µs and 8 KB, 1.4 ms and a few KB. No digit moved: two generated checks compare with another
  implementation, now also `fixed` and `float` with sixteen thousand digits and `LONG REAL` texts over their whole
  range, and a third bounds time and storage. Listed: the text that `fixed` and `float` put together is what a
  call costs now.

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

- **M2b** `dd5213a`: modules are seen through access clauses
- **M2a** `09a4055`: Companion M, Draft 2: the module facility is Lindsey and Boom's
- **MC27** `f66c946`: associate as the Report has it, beside the string
- **MC26** `4342ba3`: the owner's decisions on what the test set had left open
- **V5** `220d41b`: every harness runs a tool once more when the tool itself has died, and says so
- **MC25** `460c25a`: brief choice clauses the Report does not produce
- **MC24** `6d88968`: SKIP where no unit stands, LONG before a mode without sizes, a declared standard mode; the verifier's lines
- **MC23** `8ba9f09`: bold words inside a format text: comments, and the bold enclosed clauses behind n, f and g
- **MC22** `4cc4167`: an operator of an outer range is hidden where a range between declares a firmly related one
- **MC21** `bc67b56`: the operand of LWB, UPB and ELEMS as a balance: rows of different modes; no row display
- **MC20** `8b2d710`: the C backend read an integral denotation with leading zeros as an octal numeral
- **MC19** `90575c0`: what the front end let through: empty clauses, mixed definitions, denotations out of range
- **MC18** `0d97b7e`: soft deproceduring as often as it applies; the outputs of the test set that nobody had judged
- **MC17** `8fc42bd`: fixed where the Report's text slips: no zero before a number rounded up to 1; an undefined call is seen
- **MC16** `0afdf27`: files: a book in use, the descriptors of one path, what is left open
- **MC15** `6274c10`: the Report's generator of random numbers: last random, next random, random through them
- **MC14** `1162035`: declarations the Report forbids are refused: what a range declares once, the form of operators, related modes, the bounds of declarers, the empty program
- **MC13** `2751498`: a united value with stowed modes as an item of a transput list is straightened at run time
- **MC12** `6b1e6bd`: the bounds of united rows; clauses that yield rows in transput lists; the generator's union with VOID
- **MC7** `934aeb7`: the constituents of a union are a set; a union of one mode is refused at its declarer
- **MC10** `5505acb`: the enclosed clause of a format's unit may be a choice clause in the brief form
- **MC9** `5857616`: a cast takes any enclosed clause; a void clause that is united is the void value
- **MC11** `26cde40`: transput: the terminator of a string goes back once, the blank before a complex number's mark, flat rows
- **MC10** `6565700`: a unit of a format that is itself a routine text has a routine of its own
- **MC8** `a07ca18`: the rows of a row display of rows must have the same bounds (RR 3.3.2.b Case C): F-bounds on every engine
- **MC7** `9099e40`: a union on a cycle of unions alone is not well formed, also when the union between has no name
- **MC0** `20a89fe`: the MC ALGOL 68 Test Set as a check: a table of what each of its 190 programs must come to
- **MC6** `49724fa`: unions with VOID on the compiled engines: the place of a conformity test's truth value, the unite of an inlined void call
- **MC3** `67e0654`: the reference interpreter at bounds as far apart as integers can be; a bound its host cannot hold is said
- **MC5** `f64de6b`: REPR of an integer that is no character and the call of an undefined routine are F-undefined-value on every engine
- **MC4** `bdd78d9`: the reference interpreter runs the constituents of every nesting level from one list; semaphores nobody gave a level
- **MC3** `f152844`: strings whose upper bound lies far below the lower one are empty; a found index may be zero or negative
- **MC2** `546fd2d`: the environ of a loop: priorities do not make a clause local, the DO part lies in the WHILE part's environ
- **MC1** `ffc1e87`: a jump where a value is required yields a skip of the unit's mode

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
