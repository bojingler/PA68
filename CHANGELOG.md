# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2026-11-17

- **X83**: a row variable given to a known pure routine that only reads it in place is lent to the call, not
  copied (X82's rule at a call, and what the withdrawn X25 was after: the routine's text is looked at, so that it
  can keep the row nowhere and nothing it reaches can assign to it). `map_real` of the library takes 4.0 ms a
  round over eight million reals at 16 workers (5.5 ms), `sum_real` 6.2 ms (8.5 ms), each as with a row value.
  Repaired with it, a defect that X82 had brought: the front end died on a mode that is not well formed
  (`MODE A = STRUCT (A x)`) where such a rule asked about a row of it, instead of saying `E-MODE-2`.
- **X82** `d9f63dc`: a row variable that the body of a `DPAR FOR` only subscripts is lent to the loop, not copied: the
  creator waits for the loop, and a body that only subscripts can hand the row to nobody who outlives it (the
  effects pass decides it from the text; a body that hands the row on, trims it, asks its bounds or holds it in
  an `ASYNC` clause or a routine text takes a copy as before, and so does every loop while a C function that
  may wait runs beside the program). A loop over a row variable of eight million reals takes 3.3 ms a
  round at 16 workers (5.1 ms), as over a row value.
- **X81** `44f21b0`: the elements of a local row that hold no pointer lie at the far end of the data stack, which no
  collection reads (a collection read every data stack word by word: 10 ms for a local row of eight million
  reals, every time). The far end has no marks: a block there is given up when the near end is found released
  below its owner, the row's descriptor. A `DPAR FOR` over a row variable of eight million reals at 16 workers takes 5.1 ms a
  round (7.8 ms), `map_real` 5.8 ms (8.2 ms), `sum_real` 8.4 ms (13.0 ms).
- **X80** `59e2121`: the collector passes over a marked block whose elements hold no pointer (it walked every element of
  every row: 12 ms for a row of eight million reals at every collection, with the world stopped). A collection
  with three live rows of 64 MB takes 1.8 ms (36 ms); a `DPAR FOR` over eight million reals at 16 workers 3.3 ms
  a round (8.2 ms; the plain loop 32 ms), `map_real` of the library 8.2 ms (17.8 ms).
- **V9** `7c804da`: the checks run more side by side: the session transcripts six at a time (they were a quarter of the
  whole check), the generators 24 programs at a time, and the check itself is two halves (`make check-one`,
  `make check-two`) that a validation runs as lanes of their own. `make check` takes 8 min 50 s
  (13 min 20 s before), its halves side by side 5 min 15 s, a validation 7 min 20 s (14 min 30 s).
- **X79** `0abb00b`: a program in a file whose name has a quote, a backslash or a newline in it is compiled (the emitters
  wrote such names into their texts unescaped: it was neither an assembler text nor a C text). Found where the
  compiler built by the bootstrap compiler gets its storage: a third went into the names of the modes, put
  together a character at a time. That compiler writes the native text of a small program in 0.50 s and 1.0 GB
  (0.81 s, 1.8 GB), of the compiler itself in 18 GiB (34).
- **X78** `e6ae2a8`: the text of a program has bodies only for the routines the program needs: those a needed routine
  spawns, uses as a value, or loads from the slot their declaration stored them into. A program of one line has
  55 of the standard prelude's 1800 (natively 1809 before, through C 205); it is compiled and run in 0.9 s
  natively (1.5 s) and in 1.5 s through C (4.2 s).
- **X77** `759ad44`: formatless input reads in runs, as output writes: the characters of a value stand in one row of the
  routine, the digits of a number and the characters of a string are taken from the line as far as they stand
  there, and a stream that is read holds one line instead of every line it has read. A line of 42 characters
  read as a string took 15 µs and takes 2.7, an integer 3.3 µs and 1.7 to 2.1; a text is read in the storage of
  its longest line (200 000 lines: 313 MB at the most before, 22 MB now).
- **X76** `e2979db`: the finished lines of an output that is no terminal wait in the system layer until 64 KiB have come
  together (a write was a system call a line: two million lines by `puts` took 0.56 s and take 0.14 s). They are
  written out wherever a program could tell: where an unfinished line was written out, before the standard error
  and another descriptor of the same file are written, and before the program may wait (a read, a call of a C
  function). On a terminal, and with `PA68_OUT_LINES=1`, every line comes as it ends.
- **F6b-3** `7f7e809`: a compiled program that reads the standard input waits as inside a call that may wait: a collection
  that another worker needs does not wait for the input, and the other constituents of a parallel clause go on.
  What is read lies in C memory while the thread waits (the old text held a block of the heap in C alone).
- **F6b-2** `fd24605`: a constituent of a parallel clause inside a call of a C function that may wait (`NEST BLOCKING C`) does
  not hold the other constituents. The call is made on a helper thread; the others go on, one may write what the
  first one's `read` waits for; a program waits for a function where no constituent can run and a call is out,
  and that is no deadlock. On every engine, the reference interpreter too (it starts the call on a thread and
  finishes the instruction when the function has returned). A jump out of the clause is done when the functions
  of the constituents it leaves have returned (what they were lent may lie in what the jump leaves); a failure
  ends the program at once.
- **V8** `8e22d55`: the generator of publicized modules (`tests/tools/modpub.py`) takes a candidate program whose routine
  recurses deeper than its model can follow for one beyond the budget, and tries the next. One such candidate
  ended a whole run of 120 programs with Python's `RecursionError` (seed 2495).
- **X75** `5e98bea`: the reference interpreter brings back to C only the objects the program has changed. It wrote every
  C object it had read back before every call of a C function, and an object in storage that cannot be written
  (a constant of a library) ended it there with a segmentation fault; the compiled engines never had it. Found
  by the review of F6b-1.
- **X74** `c1c6a63`: a module of the standard environment is given to the tool, never found by its name. A file `jit.a68` on
  the search path that called its module `JIT` was taken for the standard environment where a program accessed
  `JIT`: no check of purity or of captures, the intrinsics allowed. No file is looked for under `STANDARD`, `GA68`
  and `JIT` now (`E-MOD-2`). Found by the review of F6b-1.
- **F6b-1** `2e0a90c`: the hole mark `BLOCKING`. `PROC (INT32, REF [] BITS8) INT c_read = NEST BLOCKING C "read"` says that the
  function may wait: for the call the thread is no active worker of the pool, a collection that another worker
  starts does not wait for the function to return, and what is lent stays alive. Only the user task can make
  such a call. A constituent of a parallel clause inside one still holds the other constituents (next). A hole
  has one mark (`E-SYN-51` for one given twice; `PURE` with `BLOCKING` is refused in either order).
- **F6a** `06b0d36`: the hole mark `PURE`. `PURE PROC (REAL) REAL c_floor = NEST PURE C "floor"` is a pure routine by the
  programmer's word: it is called in the iterations of a `DPAR FOR`, in a `DPAR`, an `ASYNC` clause and pure
  routine texts, on as many threads as there are workers, and the hole may stand inside such a body. The mark
  elsewhere is `E-FFI-5`; `BLOCKING` waits for its slice. The generators call marked functions inside bodies.
- **X73** `a1de450`: a field of a field of an element of a row value is read where the element lies. Natively and in the
  interactive engine `letter OF in OF mid OF row[2]`, for a row that is a value, and the same of a structure behind
  a name taken as a value, read the routine's frame at the field's offset and gave that for the field: a wrong
  value without a word (the reference interpreter and the C path were right). Old; the generated calls of C
  functions met it when they began to show results as fields of row elements.
- **V7** `621f172`: the generator with a model that the independent review of M2d-2 wrote is the second kind of
  `tests/tools/mod-gen.py` (`--kind publicized`, `tests/tools/modpub.py`): modules that publicize modules to four
  levels, hiding among them, modes that come through revelations, chains of revelations, loops and choices as
  enclosed clauses; and of a program a text that must be refused. `make check-modgen` and `make fuzz-mod` run both
  kinds.
- **X72** `1b754ab`: a loop is a range from its first symbol for the bold words. An access clause whose enclosed clause is a loop
  that begins with `FOR`, `FROM`, `BY` or `TO` revealed its modes, operators and priorities into the range around
  it: a mode of that range was taken inside the loop where the module's was meant, and the module's stayed behind.
- **X71** `c5d2005`: a text that begins with `MODULE` and has no module indication behind it is told by the parser, and no tool
  ends behind that (the units' kinds were asked of a module without a name).

## 2026-11-16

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
