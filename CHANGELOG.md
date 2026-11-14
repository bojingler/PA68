# PA/68 change log

What has landed, newest first. An entry gets shorter as it ages: the slices of the newest series have a few
sentences, those of the days before a line, older work a line for a work package. The full account of a change is
the message of its commit (`git show <hash>`; a subject begins with the slice's name, so `git log --grep='^X34:'`
finds one), and what stays true is in `doc/` and `spec/`. What comes next is in `ROADMAP.md`.

## 2026-11-14

- **MC31**: a real written under a format with an exponent frame has the digits of its value. The picture editor
  multiplied the number by ten or by a tenth until it had the picture's digits before the point (the Report's
  `standardize`), and every multiplication rounded: 1.0e-300 under `+d.16de+3d` came out as
  9.9999999999999929e-301, the largest real as a number that could not be read back, and an infinity made the
  program run for ever. The digits and the power of ten are now those of `float`, taken from the exact value and
  rounded once; a value that is no number is a value error. A check compares two thousand numbers an engine with
  another implementation. Measured on the way and listed: the digits of a real with a large exponent cost much, in
  every conversion.
- **MC30** `2039fa8`: a real that is read is the correctly rounded value of its format, without a format and under one. The
  formatless reader took the digits as an integer and divided by ten step by step: 2.01 came back a unit in the last
  place high, a `LONG REAL` was read with the precision of `REAL`, and a text of many digits with a large exponent
  ended the program with a real overflow although its value was in range. The readers now use the exact
  conversion that denotations have. A check compares two thousand texts an engine with another implementation.
  The program of the MC Test Set that showed it is right. Found on the way and listed: a real written under a
  format with an exponent frame is not exact.
- **MC29** `998ac5b`: a file established or opened on the stand back channel is linked with a book, as the Report has it: it is
  read and written, `reset` and `set` at will. It was an output stream, so a program could only write it. The book
  is in memory and lies in the file its identification names: read at `open`, written at `close` and `lock`, and
  also where the program ends with the file still open (not when it fails). The program of the MC Test Set that
  waited for it runs; it shows an older defect, now listed: a real read without a format is not correctly rounded.
- **MC28** `25e1fc4`: `backspace` and `set char number` work on output streams. They did nothing on the standard
  output and on a file being written, since a stream had given every character away at once; now the engines hold
  the line that is being written until it is ended, and what is put after a step back takes the place of what
  stood there. A line that had to be written out unfinished (before the standard input is read, when the same file
  is read beside its writer, at `close`) cannot be stepped back into: `F-transput`. The two outputs of the MC Test
  Set that were judged wrong are right. Files are written a line at a time instead of a call at a time.
- **M2c-1** `bd61c21`: an access clause invokes the modules it names, in Lindsey and Boom's order, and revokes them when
  its clause has yielded; a postlude is elaborated then, and a module nobody accesses is never elaborated. `stop`
  elaborates no postlude, `GOTO fin` does, and `stop` does under `PR stop: revoke PR`. A module is elaborated at most
  once in a program: an access clause that would invoke in a routine, a loop, a parallel clause, behind a label or a
  second time is refused (`E-MOD-14`); a session keeps its modules.
- **X56** `bd61c21`: the JIT engine runs a program given as a file as one attempt with its preludes; a failing prelude
  had status 2 there, and a module beside the program was not found.
- **X57** `3f9f6dd`: `GOTO stop` inside a unit of a `DPAR`, the body of a `DPAR FOR` or of a future ends the program on
  the reference interpreter too, which died of it.
- **X58** `0209f2b`: a jump without a label (`GOTO TRUE`) is a syntax error; it ended the front end before any
  diagnostic was written.
- **The MC Test Set** `0a1ddd3`: the documents refer to it through <https://www.algol68.org>.
- **M2a2** `2eded54`: Companion M, Draft 3: `stop` and the postludes, `fin`, the pragmat; holes for ALGOL 68 text and
  egg packets are not provided.
- **X54** `dff5dd2`: a routine made inside a deterministic body over a value the body holds has the body's scope, in a
  module as in a program: as the body's result it fails with `F-scope`; one that applies the standard environment
  alone may leave.
- **X55** `961d5ae`: a failure inside a routine of an earlier input of a session is reported at the same line by the
  interpreting and the compiled session.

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

- **F5** `80c7bf9`: C objects as values and names
- **SL4** `48620da`: UTF-8 in the library (ENCODINGS) and texts as C has them (CTEXTS)
- **F4** `b5c3868`: structures by value through C, names of structures, FOREIGN
- **X53** `be9b5c0`: small structures as results in the native backend, two defects
- **V4** `a044996`: generated calls of C functions
- **X52** `c6d9373`: what the review of the foreign interface found
- **F3** `baeeff3`: names and rows lent to a C function for the call
- **X51** `f168191`: the session shows an input that begins with an earlier input's operator
- **F2** `38a4cee`: libraries named in a link pragmat, and every scalar through a C hole
- **F1** `2ddecd2`: a C function called through a formal hole, on every engine
- **X50** `93da78b`: the routines of a format have the scope and the frame of its environ
- **X49** `94e2477`: a dynamic replicator takes an enclosed clause
- **X48** `9fdbf49`: a format is assigned to a FORMAT variable
- **SL3** `4229fdb`: the classes and the case of the characters, for all of Unicode (CHARS)
- **X47** `fa46287`: a real and an integral operand of I make a complex number
- **SL2** `8e58a98`: the texts made of texts (split, lines, words, join, replace, translate)
- **X46** `8b3ca22`: the enclosed clause of an access clause stands in the position of the access clause
- **X45** `ed66d79`: a lone number given to a transput routine is printed as the number
- **X44** `6b0cc85`: a mode declaration without an indication no longer ends the mode pass in a fault
- **X42** `86eb41e`: a bound of a mode declaration that declares is a routine of its own
- **X43** `b1cf3e1`: a stack or a heap that runs out is the failure resource exhaustion
- **X41** `3fa18c9`: a DPAR FOR has a TO part and no WHILE part
- **V3** `e79360c`: a program that takes memory without an end is ended by the check that runs it
- **X40** `fc1e4fe`: a pure routine text that is never a value stays a closure
- **V2** `ca09f27`: a tool that recurses without an end fails by itself
- **X35** `7a0c15f`: the frozen environment of a pure routine text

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
