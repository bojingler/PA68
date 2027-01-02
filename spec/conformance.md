# Conformance Statement — Parallel ALGOL-68 (“PA/68”)

## Companion document C, Draft 1

**Status:** Draft, true of the implementation it is released with.

This statement says, construct by construct, what the implementation does of

- the Foundation Specification (Release 1.3.1 with its Amendments 1 to 9);
- the Revised Report it builds on;
- Companion M (`spec/modules.md`);
- Companion F (`spec/foreign_interface.md`);
- Companion V (`spec/vec.md`).

A construct is implemented, or excluded by name with the reason and the place where a program meets the exclusion.

Two more kinds are named, each with what there is instead: an optional construct that is not there, and a rule that
stands and that release 1.0 is still to keep.

### What stands elsewhere

This statement restates nothing:

- the specification says what a construct means;
- `spec/manifest.md` says what PA/68 chooses where the Report leaves the choice;
- `doc/diagnostics.md` says what each code means.

### How its sentences are held

Every sentence here that says something works or fails was tried on the four engines: `pa68run`, `pa68nrun`, `pa68crun`
and `pa68jrun`.

Where a test of the repository holds the claim, the row names it, and the whole check (`make check`) runs it on every
change.

### Reading conventions

- “Foundation §n” is the Foundation Specification.
- “RR” is the Revised Report in the edition of Foundation §0.2.
- “M §n” is Companion M, “F §n” Companion F, “V §n” Companion V.
- “manifest n” is a section of `spec/manifest.md`.
- “Below” in a table leads to a heading behind it.

### The column “Status”

| Word | Meaning |
|---|---|
| **yes** | implemented as specified |
| **chosen** | implemented; the Report or the specification leaves the choice, and the manifest states PA/68's |
| **otherwise** | implemented, and not as the specification says; the row says how, and why |
| **excluded** | left out by a decision of PA/68's owner or of a companion; the row says what a program meets instead, and “not in 1.0” where release 1.0 is without it |
| **optional** | the Foundation leaves the construct to the implementation, and it is not there; the row says what a program meets instead |
| **not provided** | the rule stands, and release 1.0 is to keep it; the row says what there is instead |

### What “not in 1.0” means

Where a row says “not in 1.0”, a later release may provide the construct. That refuses no program accepted now.

`doc/differences.md` says what to write meanwhile.

### What is promised of names

From the release 1.0.0-beta.1 on a program that is accepted keeps its meaning.

The promise covers the language. A name that a library module publicizes keeps its mode and its meaning.

A later release may add names to a module, and a program that accesses the whole module may then be refused or identify
the new name.

#### The names of the library

- `tests/library.frozen` has the names and their modes (`make check-library`).
- What `CHARS` says of a character, and where `words` divides a text, follows the version of Unicode that
  `unicode_version` names.
- The modules `CHARTABLES` and `KERNELS`, which serve other modules of the library, are outside the promise.
- The compiler warns where a name of the library hides one of the program's own (`W-hidden`).

`doc/libraries.md`, “Your names and the library's”, says how a program is written that no addition can change.

### The engines

“Every engine” means the reference interpreter, the compiled engines (natively and through C) and the interactive
engine.

The reference interpreter of the first stage, built by GNU Algol 68, has limits of its host that the others do not have.
Section 11 lists them.

### Contents

| Section | Subject |
|---|---|
| [1](#1-representation-rr-9-manifest-3-4-foundation-11) | stropping, comments, pragmats, characters, Markdown units |
| [2](#2-modes-rr-213-46-47-7-foundation-21-to-23-manifest-2) | modes, sizes, deflexing, unions |
| [3](#3-clauses-declarations-and-units-rr-3-4-5-8-foundation-24-to-212) | clauses, declarations, units, coercions, scopes |
| [4](#4-the-standard-environment-rr-10-foundation-38-9) | operators, functions, transput, files |
| [5](#5-choices-and-undefined-situations-foundation-04-07-manifest-6-7-10) | selected orders, failures, limits |
| [6](#6-report-concurrency-foundation-4) | parallel clauses, semaphores, the memory model |
| [7](#7-the-deterministic-extensions-foundation-16-17-213-5-6-8) | profiles, `VEC`, futures, deterministic bodies, pure routines |
| [8](#8-modules-companion-m-foundation-410) | modules and access clauses |
| [9](#9-the-foreign-interface-companion-f) | C functions, C objects, callbacks |
| [10](#10-the-tools-and-the-observability-companion-specobservabilitymd) | diagnostics, checks, separate compilation |
| [11](#11-limits-of-single-engines) | what one engine does not do |
| [12](#12-the-mc-algol-68-test-set) | what the test set's programs come to |

---

## 1. Representation (RR 9, manifest 3, 4; Foundation §1.1)

### Stropping

| Construct | Status | Where a program meets it |
|---|---|---|
| UPPER stropping, bold words of letters and digits folded to capitals | yes | every program |
| POINT stropping | yes | every tool reads the program in it with `--point` (manifest 4.2; `tests/run/point.a68`); without the switch `.BEGIN` is refused (`E-LEX-100`) |
| RES stropping | excluded | not in 1.0 (manifest 4.2): reserved words in small letters are read as tags, and the program is refused (`E-SYN-20`, `E-ID-2`) |
| SUPPER stropping (GNU Algol 68's) | chosen | with `--supper`, a compatibility regime for texts written for GNU Algol 68, in no profile of PA/68 |

### Comments, pragmats and tags

| Construct | Status | Where a program meets it |
|---|---|---|
| comments `# #`, `¢ ¢`, `CO CO`, `COMMENT COMMENT`, `{ }` (nesting), `NOTE ETON` with `--gnu` | yes | `tests/lex/conventions.a68` |
| pragmats `PR PR`, `PRAGMAT PRAGMAT` | yes | six are read (`check`, `link`, `real exceptions`, `stop: revoke`, `main stack`, `task stack`; `doc/options.md`), any other is passed over and told by `W-pragmat`, and may be given a meaning (manifest 4.4; `tests/run/pragmat_unknown.a68`) |
| tags with blanks and underscores in them (`rec db query` is `recdbquery`) | yes | manifest 4.3 |

### Characters and source texts

| Construct | Status | Where a program meets it |
|---|---|---|
| worthy characters, the cent sign and `⏨` | yes | an unworthy one is `E-LEX-100` |
| UTF-8 sources; a malformed sequence refused (manifest 3.3) | yes | `E-LEX-100` (below) |
| string breaks `''`, `'n`, `'t`, `'r`, `'f`, `'(u0041)` | chosen | manifest 3.4; a wrong one is `E-LEX-105` |
| Markdown units (`.a68.md`) | chosen | the fenced blocks are the program (manifest 4.8; `tests/run/*.a68.md`) |

#### Malformed UTF-8 in a source

A malformed sequence is `E-LEX-100` wherever it stands, at both stages: in a comment, a string, a format text and the
prose of a Markdown source too. The tools of both stages read it as U+FFFD by maximal subparts.

The replacement character U+FFFD written in a source is refused too; a string writes it `'(uFFFD)`.

The tests are `tests/run/fail_malformed_utf8.a68` and `fail_malformed_end_*`.

---

## 2. Modes (RR 2.1.3, 4.6, 4.7, 7; Foundation §2.1 to §2.3; manifest 2)

### The modes and their sizes

| Construct | Status | Where a program meets it |
|---|---|---|
| `INT`, `REAL`, `BOOL`, `CHAR`, `BITS`, `BYTES`, `STRING`, `COMPL`, `SEMA`, `FILE`, `CHANNEL`, `FORMAT` | yes | |
| the sizes (below) | chosen | manifest 2; the enquiries of manifest 2.4 have those values |
| a size beyond those (RR 2.1.3.1.d) | chosen | `E-SYN-61`; with `--fold-sizes` every tool reads it as the longest or the shortest (manifest 2.6; `tests/run/sizes_folded.a68`, `fail_sizes_folded.a68`) |
| `REF`, `PROC`, `STRUCT`, `UNION`, rows of one or more dimensions, `FLEX` | yes | the number of dimensions has no limit of its own |

#### The sizes

- Integers and bits: 8, 16, 32, 64 and 128 bits, `LONG LONG` as `LONG`.
- Reals: FP4, FP8, binary32, binary64, FP80.
- `BYTES`: 8 to 128 characters.

The first-stage reference interpreter computes `LONG REAL` in binary64 (section 11).

### Well-formedness, equivalence and deflexing

| Construct | Status | Where a program meets it |
|---|---|---|
| recursive modes, well formed by RR 7.4 and not by “a cycle through `REF` or `PROC`” (Foundation §2.3) | yes | `MODE A = REF A` and `MODE P = PROC P` are `E-MODE-2`; `MODE Q = PROC (REF Q) REF Q` is taken |
| equivalence of modes (RR 7.3) | yes | |
| deflexing of values, all the way down (RR 4.7.1) | yes | `tests/run/deflex_unions.a68` |
| deflexing of a formal declarer (RR 4.6.1.b): in a routine mode, `PURE` or not, after `FUT`, in a union, and by itself (Foundation §2.13.1, Amendment 4) | yes | below |
| a mode declaration with an actual declarer (RR 4.2.1.b) | yes | a row without bounds there is `E-MODE-136` (below) |

#### Formal declarers that deflex

| Written | Is |
|---|---|
| `PROC (STRING) INT` | `PROC ([] CHAR) INT` |
| `FUT STRING` | `FUT [] CHAR` |
| `UNION ([] STRING, INT)` | `UNION ([] [] CHAR, INT)` |
| `STRING s = ...` | declares `s` of the mode `[] CHAR` |

The tests are `tests/run/formal_deflex.a68` and `tests/modes/formal_deflex_modes.a68`.

GNU Algol 68 and Algol 68 Genie keep the spellings as written: a routine of the one is no value of the other there.

#### A program that names both spellings

- A conformity clause whose specifiers name both takes the first that fits.
- An operator of an inner range on one hides one outside on the other, a module's too.

The test is `tests/run/formal_spellings.a68`.

#### What is refused of both spellings

| What | Code |
|---|---|
| a union of both | `E-MODE-103` |
| a union of one and a name of the other | `E-MODE-138` |
| two operators of one range on operands they relate | `E-ID-7` |
| two modules of one revelation that publicize such operators | `E-MOD-3` |

The tests are `tests/run/fail_formal_spellings.a68` and `fail_formal_reveal.a68`.

#### A row without bounds in a mode declaration

`MODE Bag = STRUCT ([] INT items)` is `E-MODE-136` (`tests/run/fail_mode_bounds.a68`). One writes

- `FLEX [1 : 0]` for a row of any length;
- `REF []` for a row another owns.

Behind `REF`, in a union and in a routine mode a row has no bounds (`tests/run/mode_flex_fields.a68`).

### Unions and flexible rows

| Construct | Status | Where a program meets it |
|---|---|---|
| a union of one mode, an incestuous union (rule s of RR 4.6.1, RR 4.7.1.f) | yes | `E-MODE-103`, `E-MODE-138` |
| two operators of one range whose operands are unions that are firmly related (RR 7.1.1.k, l) | yes | `E-ID-7` (below) |
| transient names of the parts of a flexible row (RR 2.1.3.6.c; Foundation §2.2) | yes | kept, such a name is `E-MODE-145` |
| a flexible name takes rows of other bounds; a name that is not flexible does not | yes | `F-bounds` for the second |

#### Operators on unions that share a mode

`OP F = (UNION (INT, BOOL) a) INT` beside `OP F = (UNION (INT, CHAR) a) INT` is `E-ID-7`
(`tests/run/fail_firm_unions.a68`). Algol 68 Genie takes them.

Such an operator of an inner range hides the outer one (`tests/run/fail_firm_unions_hidden.a68`).

---

## 3. Clauses, declarations and units (RR 3, 4, 5, 8; Foundation §2.4 to §2.12)

### Clauses

| Construct | Status | Where a program meets it |
|---|---|---|
| serial clauses with labels and completers (`EXIT`) | yes | a declaration behind a label of the same clause is `E-SYN-35` (RR 3.2.1.b); a comma between the units of a series, in an enquiry, a part of a choice clause or of a loop, `E-SYN-100` |
| a semicolon before the closing symbol of a clause (not produced by RR 3.2.1.b) | otherwise | taken as if it were not there and told (`W-separator`); an empty clause and a comma, a label or `EXIT` with no unit behind are `E-SYN-41`, such a comma in a call `E-MODE-123` |
| collateral clauses; parallel clauses (`PAR`) | yes | section 6 |
| conditional, case and conformity clauses, with `ELIF`, `OUSE`, `OUT` and their brief forms | yes | a conformity clause without `OUT` that names no alternative for a constituent is told (`W-conformity`); the words of one kind in a clause of the other are `E-SYN-10`; two kinds mixed `E-SYN-102`, `E-MODE-142`, `E-MODE-150` |
| loops with `FOR`, `FROM`, `BY`, `TO`, `WHILE`; the loop's environ elaborated once (RR 3.5.2) | yes | one whose control would pass the integers ends behind the last of them (manifest 7) |

### Declarations and units

| Construct | Status | Where a program meets it |
|---|---|---|
| mode, priority, identity, variable, operation and routine declarations | yes | `E-SYN-39`, `E-SYN-40`, `E-SYN-43` for the forms the Report does not produce |
| the bounds of a mode declaration elaborated where the mode is applied, in an environ around the declaration's (RR 4.6.2) | yes | `tests/run/mode_bounds.a68` |
| assignations, identity relations (`IS`, `ISNT`, `:=:`; two trims of one row are two names, manifest 7), generators (`LOC`, `HEAP`), selections, slices, trims, revised lower bounds (`@`), calls, formulas, routine texts, jumps, casts | yes | |
| a jump where a routine is required (RR 5.4.4.2) | yes | one without parameters: the routine that jumps; one with parameters: the jump is made, and told (`W-jump`) where it is the whole of what is given |
| hips: `SKIP`, `NIL`, jumps in strong positions only (Foundation §2.5) | yes | `SKIP` where no unit stands is `E-SYN-45`, a hip where no strong position gives a mode `E-MODE-111`, `NIL` where the mode is no name's or as a statement `E-MODE-115`, or in a clause whose yield is dereferenced `E-MODE-134` |
| displays and vacuums in strong positions only, of two units at least (Foundation §2.8) | yes | `E-MODE-118`, `E-MODE-128`, `E-MODE-129` |
| denotations of every size | yes | one its mode cannot hold is `E-MODE-139` |

### Coercions, identification and scopes

| Construct | Status | Where a program meets it |
|---|---|---|
| the coercions: deproceduring, dereferencing, uniting, widening, rowing, voiding (RR 6); balancing | yes | `E-MODE-110`, `E-MODE-112`, `E-MODE-113` |
| identification (RR 7.2), an outer operator hidden by a firmly related one of an inner range (RR 7.2.1.a) | yes | `tests/run/fail_hidden_operator.a68` |
| a tag declared in an inner range hides that tag of an outer one, a label and an identifier each other too (RR 7.1.1, 7.2.1.a) | yes | `tests/run/fail_label_hidden.a68`, `tests/run/fail_identifier_hidden.a68`, `tests/run/label_beside.a68` |
| the scope of a routine is its necessary environ (Foundation §2.10) | yes | a routine text that needs nothing of a block leaves it |
| scope conditions checked statically where they can be and at run time otherwise (Foundation §2.10, §2.11) | yes | `F-scope`; told before the run where the scope pass sees it (`W-scope`) |
| the scope of a heap name: older than the outermost range of the program (RR 5.2.3.2.a) | chosen | a routine over the outermost range assigned to a heap name is `F-scope` (manifest 7) |
| the environ of the actual parameters of a call and the operands of a formula (RR 5.4.3.2.a, 5.4.2.2) | chosen | a name that a local generator makes there is local to it: `INT v = (LOC INT := 0) +:= 1` is `F-scope` (manifest 7) |

---

## 4. The standard environment (RR 10; Foundation §3.8, §9)

### Enquiries, operators and functions

| Construct | Status | Where a program meets it |
|---|---|---|
| the environment enquiries, the standard characters (`flip`, `flop`, `errorchar`, `null character`, `blank`) | chosen | manifest 2.4, 3.2 |
| the operators of every size: arithmetic, `BITS`, `BYTES` (`bytes pack`, `ELEM`), `COMPL`, strings, `LWB`, `UPB`; `ELEMS` and `XOR` of bits beyond the Report's (manifest 4.6) | yes | `ABS` of a word with its first bit set is the negative integer of that pattern, `ROUND` of a half goes away from zero |
| the operators that widen an integral operand (Foundation §9.1, Amendment 5) | yes | at `SHORT SHORT` and `SHORT SHORT SHORT` the integer at its exact value, at the other sizes widened first, as the Report writes it (`tests/run/mixed_forms.a68`, `tests/fp/mixed_forms_long.a68`) |
| integral arithmetic beyond its size | chosen | wraps; `--check=overflow` makes it `F-integral-overflow`, which the reference interpreter and the interactive engine check by default and the compiled engines do not (`doc/options.md`) |
| the mathematical functions of every format, `pi` | chosen | one implementation per format, the same bits on every engine but the reference interpreter of the first stage (section 11; manifest 9, `doc/floating.md`) |
| `SEMA`, `LEVEL`, `UP`, `DOWN` (RR 10.2.4) | yes | a semaphore nobody gave a level is `F-nil-dereference` |

### Random numbers

| Construct | Status | Where a program meets it |
|---|---|---|
| `L next random`, `L last random`, `L random` of every size (RR 10.2.3.12.k, 10.5.1) | yes | a state and a sequence of its own for each size; the sequences belong to the language (`doc/libraries/random.md`, `tests/tools/random-check.py`) |
| `L last random` begins at `ROUND (L max int / L 2)` (RR 10.5.1.a) | chosen | worked out in integers: at the two smallest sizes `L max int` is no value of `L REAL` |

### Conversions and transput routines

| Construct | Status | Where a program meets it |
|---|---|---|
| `whole`, `fixed`, `float`, `char in string`; conversions correctly rounded (manifest 9) | yes | below |
| formatless, formatted and binary transput; `print`, `read`, `put`, `get`, `printf`, `readf`, `putf`, `getf`, `putbin`, `getbin` | yes | `tests/transput`; the syntax of a format text is checked (`E-SYN-46` to `E-SYN-50`) |
| the modes of what transput takes, `simplout` and `simplin` (RR 10.3.2.2.a, b) | yes | hidden, as in the Report: a program that wants one declares the union |
| the union `number` of the conversions (RR 10.3.2.1.a), hidden in the Report | otherwise | provided as `NUMBER` (manifest 12; `tests/run/number_provided.a68`) |
| when the list given to `put`, `get` and their like is taken apart (RR 10.3.3.1.a, 10.3.3.2.a) | otherwise | the whole list before the call, so that a routine is given plain items; in the Report each item when its turn comes. A `NIL` name of a row or a structure fails before anything is read (`doc/transput/values.md`) |
| conversion keys (RR 10.3.1.2.d, 10.3.1.3.dd) | chosen | one key, which every channel has: a character is its own external character, the external text is UTF-8. A key that `standconv` has not yielded is undefined (`F-transput`) |
| a write the system refuses | chosen | `F-transput` with the system's text, status 1 |

#### What the conversions are held to

`fixed` and `float` are held to the Report's text in rational arithmetic, the reading of reals to a correctly rounded
conversion (`make check-lib`: `tests/tools/realwrite-check.py`, `realread-check.py`).

### Books and files

| Construct | Status | Where a program meets it |
|---|---|---|
| files and channels: `open`, `establish`, `create`, `associate`, `close`, `lock`, `scratch`, the standard channels and files, `make term`, `standconv`, `make conv` | yes | files on the stand back channel lie in the file their identification names (`tests/transput/books.a68`) |
| `associate` with the Report's rows of characters and with the name of a string | chosen | `tests/transput/associate.a68`; the string receives the text at every new line and at `close` |
| the pages, lines and characters that `establish` is given | yes | they bound the book (below) |
| `backspace`, `set char number` on an output stream | chosen | the position steps back in the line being written, not behind what has been written out, and nothing is put in the place of that (`F-transput` there; manifest 12, `doc/transput.md`) |
| the length of a line of an output stream | chosen | no end: a line of an output stream goes on (`doc/transput.md`); three programs of the MC Test Set that write until the line ends are not run (section 12) |
| a `FILE` value and its event routines | yes | a copy of a `FILE` has event routines of its own and shares the position with the original |
| `flush` | yes | an extension of the prelude: what a file holds goes where its text goes, and the file stays open |

#### The bounds that `establish` gives

The sizes bound a stream on the stand out channel and a named book on the stand back channel. Writing behind the last
page calls `on physical file end`, `F-transput` without a routine.

A size not above 0 is no bound, an extension (manifest 12, `tests/transput/establish_pages.a68`).

### Events

| Construct | Status | Where a program meets it |
|---|---|---|
| events: `on logical file end`, `on physical file end`, `on page end`, `on line end`, `on format end`, `on value error`, `on char error` | yes | |
| an event routine that yields `TRUE` and has changed nothing, and a format that begins again and ends again for the same value with nothing changed (Foundation §3.8, Amendments 2, 6, 7 and 8) | yes | `F-event-not-mended` (below) |
| an event routine whose environ has ended, called by the file | chosen | `F-scope` where the file calls it, whatever the environ is: a range, a clause of labels, a loop's control, the specification of a conformity clause; a routine of a format likewise. The message names the setter |
| a routine of a format whose environ has ended, called by the file | chosen | `F-scope` where the file calls it; a routine whose own environ lives is called (`tests/run/fail_format_scope_block.a68`, `format_scope_own.a68`) |

#### Events reported as mended

What counts as a change is the Foundation's; what the message names is in manifest 12.

The tests are listed in `doc/testlists.md`, “Transput events reported as mended” and “A format that begins again”.

### What a read finds

| Construct | Status | Where a program meets it |
|---|---|---|
| a file read while the program writes it or makes it anew through another descriptor; a pipe or a named pipe read by its name | chosen | below |
| bytes that are no UTF-8 in what a program reads | chosen | below |

#### A file that is written meanwhile

- A read takes what the file holds at the program's place when it is made, on every engine.
- Of a pipe it takes a line when its newline has come, on every engine.
- The descriptors of one file are one file whatever its names.

The tests are `tests/run/files_anew.a68`, `files_devices.a68` and `tests/tools/pipes-check.py`; the rules stand in
`doc/transput/streams.md`, "When a file is read".

#### `fopen` of the GNU compatibility layer

The layer's `fopen` takes its flags with GNU Algol 68's values and meaning (`tests/run/files_flags.a68`).

#### Bytes that are no UTF-8

PA/68 has the Unicode Standard's substitution of maximal subparts: one U+FFFD for each ill-formed sequence, the
well-formed bytes behind it kept, by every way of reading.

The tests are `tests/tools/pipes-check.py` and `tests/native/reader_test.c`; the rule stands in
`doc/transput/streams.md`, "When a file is read".

### The structure around a program

| Construct | Status | Where a program meets it |
|---|---|---|
| program structure: the particular prelude and postlude, the label `stop`, one user task, an empty system task list (RR 10.1, 10.4, 10.5; Foundation §4.9) | chosen | |
| the library prelude for extension libraries (Foundation §9.4) | otherwise | the libraries are modules found by name (`rt/lib`, `doc/libraries.md`): `ROWS`, `PARALLEL`, `RANDOM`, `TEXTS`, `CHARS`, `ENCODINGS`, `CTEXTS` |
| the purity classification of the standard environment (Foundation §9.3) | yes | `doc/purity.md`; `random` inside a deterministic body is `E-EFF-4` |

---

## 5. Choices and undefined situations (Foundation §0.4, §0.7; manifest 6, 7, 10)

### Selected orders

| Construct | Status | Where a program meets it |
|---|---|---|
| S1, S2, S3, S5 to S9: the selected orders of manifest 6 (collateral units, displays, operands, destination before source, `FROM` `BY` `TO` once, bounds, identity relations, declarations) | chosen | as the manifest says |
| S11: of several specifications that take the value, the first in the text | chosen | `tests/run/left_open.a68` |
| S4: the order of the primary and the actual parameters of a call | chosen | the primary first, then the actual parameters in source order (below) |

#### The order of a call

Every engine, with and without the optimiser, elaborates the primary first and then the actual parameters in source
order.

`tests/run/call_order.a68` has as primaries

- a routine variable a parameter assigns;
- a call;
- a closed clause;
- a choice;
- a deprocedured identifier;
- a slice.

An identifier applied before its declaration fails before the parameters (`tests/run/fail_call_order.a68`).

### Failures of operations

| Construct | Status | Where a program meets it |
|---|---|---|
| a subscript or a trim outside its row; a row of other bounds assigned to a name that is not flexible | chosen | `F-bounds` (the `bounds` check; `--check=no-bounds` drops it in compiled code) |
| integral division by zero | chosen | `F-division-by-zero` |
| real division by zero, real overflow, an invalid real operation | chosen | the `real` check (below) |
| dereferencing `NIL` | chosen | `F-nil-dereference` |
| an undefined value where it is detected: `REPR` of what is no character, a call of an undefined routine, an application before its declaration is elaborated | chosen | `F-undefined-value` (below) |
| every task halted at `DOWN` (Foundation §4.3) | chosen | `F-deadlock`, status 72 |
| a zero step of a `DPAR FOR` | chosen | `F-loop-step` |
| `assert` of a false condition | chosen | `F-assertion`, always checked |
| storage that a program reads before it writes it | chosen | the zero pattern of its mode on every engine: zeros, `FALSE`, blanks, `NIL` (manifest 7); a row has the bounds of its declarer, and the pattern in every element |

#### Real operations under the `real` check

The `real` check is the default. Under it

- a real or complex division by zero is `F-division-by-zero` (manifest 7);
- so are a real or complex number to a negative power whose power is zero, and zero to a negative real power;
- an overflow or an invalid operation is `F-real-exception`, also in a part of a complex result.

With `PR real exceptions ieee PR` or `--check=no-real` the IEEE 754 values propagate.

#### An application before its declaration

`F-undefined-value` names on every engine what was applied:

- the identifier or the operator;
- the module declared in a range;
- the mode whose bound is a routine of its own.

The compiler also tells it before the run where it sees it (`W-before`).

A mode applied through the declarer of another mode declaration is told too (`tests/run/fail_before_bound_deep.a68`).

### Limits

| Construct | Status | Where a program meets it |
|---|---|---|
| the stack or the memory exhausted, a row beyond the address space | chosen | `F-resource-exhaustion`, status 71, on every engine (below) |
| the size of the stacks (Foundation §8.7) | chosen | `PR main stack SIZE PR`, `PR task stack SIZE PR` in the program, or `PA68_MAIN_STACK`, `PA68_TASK_STACK` (manifest 10); a size that is none is `E-SYN-58` (`tests/run/stack_pragmat_forms.a68`) |
| a dimension with more than `max int` elements, a trim whose upper bound is no integer | chosen | `F-implementation`, status 70 (manifest 10); a row without elements has any bounds (`[max int : - max int]`) |
| a nesting of brackets deeper than 1024 levels | chosen | `E-SYN-1` (manifest 10; `tests/run/fail_nesting.a68`) |
| a value of 2^31 - 16 bytes or more, natively or for a C function | chosen | `E-MODE-148` (manifest 10; `tests/run/fail_large_values.a68`) |

#### An exhausted stack or memory

The reference interpreter fails by the depth of its calls (manifest 10, `PA68_CALL_DEPTH`). Section 11 has its memory
and the interactive engine's.

A task's stack is the task's failure where the runtime can unwind it (manifest 10).

---

## 6. Report concurrency (Foundation §4)

### Parallel clauses

| Construct | Status | Where a program meets it |
|---|---|---|
| parallel clauses with concurrent progress (Foundation §4.2) | chosen | the constituents are fibers of one thread that change only where one waits or ends (below); litmus L2 prints 42 |
| a jump out of a parallel clause ends its other constituents (Foundation §4.3) | yes | |
| a failure in a constituent is a program failure | yes | |
| several constituents fail; a failure while the others are halted (Foundation §4.3, Amendment 1) | yes | one failure is the program's and the others are dropped, and it is never `F-deadlock` (`tests/run/fail_par_two_fail.a68`, `fail_par_fail_halted.a68`) |
| a failure and a jump to `stop` while a sibling is inside a call of foreign code (Foundation §4.3, §8.9, Amendment 8) | yes | the program ends with that call in progress (`tests/run/fail_beside_call.a68`, `tests/run/stop_beside_call.a68`; Companion F §5.4) |
| every task halted while a durable callback lives (Foundation §4.3, Amendment 3) | yes | the program waits for the call; released, it is `F-deadlock` (`doc/testlists.md`, “`deadlock` with durable callbacks”) |
| a call of a C function marked `BLOCKING` in a constituent (F §5.3) | yes | the other constituents go on while it waits (F §12) |

#### Where the constituents change

- at a `DOWN` that would halt;
- at the end of a constituent;
- at a parallel clause of its own;
- at a call of a C function that is marked `BLOCKING`;
- at a read that waits, and at the opening of a named pipe (`doc/cabi/tasks.md`).

### The memory model

| Construct | Status | Where a program meets it |
|---|---|---|
| the memory model SC-IA with the inseparable actions I1 to I6 (Foundation §4.4.2, §4.4.3) | yes | the constituents are fibers of one thread (the table above), so every execution is an interleaving of whole actions |
| the relaxed memory model (Foundation §4.4.5) | optional | `--memory-model=relaxed` is an unknown switch (status 2), `PR memory model relaxed PR` is passed over and told (`W-pragmat`) |

---

## 7. The deterministic extensions (Foundation §1.6, §1.7, §2.13, §5, §6, §8)

### Profiles and vector storage

| Construct | Status | Where a program meets it |
|---|---|---|
| the Report profile and the extended profile, a unit's profile recorded and its pragmat (Foundation §0.3, §1.7; manifest 5) | yes | the command line chooses (below) |
| the vector generator `VEC` (V §2, §3) | yes | below |
| devices for vector storage and the work on it (V §4 to §7) | yes | below, "Companion V, part by part", with what is not there |

#### The two profiles

- With `--report` every tool reads the program with neither the extensions' words nor the module facility's reserved,
  and the compiler records the profile at the head of its text (`tests/run/report_profile.a68`).
- Without it a Report program that declares such a word is refused (a syntax error).

Only the program has a profile, `PR profile ... PR` is passed over (`W-pragmat`), a session of `pa68i` refuses the
switch.

`E-MOD-5` is never issued: a program of the Report profile accesses no module.

V §1.5 says which of its statements bind.

#### Companion V, part by part

`make check-vec` runs the programs of `tests/vec` on simulated devices and on stand-ins for the libraries of OpenCL and
of CUDA. A program has one output for all of them.

| Construct | Status | Where a program meets it |
|---|---|---|
| the forms of a vector generator (V §2.1, §2.2) | yes | `tests/run/vec.a68`, `tests/run/vec_heap.a68` |
| the reserved words (V §2.3) | yes | `E-SYN-53`, `E-MOD-1`: `tests/run/fail_vec_reserved.a68`, `tests/run/fail_facility_words.a68` |
| the name's scope, the bounds, the initial value, the failures: those of a heap generator (V §3.1, §3.2) | yes | `tests/run/vec_heap.a68`, `fail_vec_heap_scope.a68`, `fail_vec_heap_bounds.a68`, `fail_vec_heap_room.a68` |
| any declarer, and the warning `W-vec` (V §3.4) | yes | `tests/run/vec.a68`, `tests/run/vec_heap.a68` |
| values to the bit, the zeros' signs, the signs of what is no number (V §4.1) | yes | `tests/vec/offer/noreal.a68`, `tests/vec/bodies/body_nansigns.a68` |
| failures by class, position, task path and index (V §4.2) | yes | `tests/vec/bodies/body_fail_last.a68` and its kin |
| a device that fails or is lost, and a loss that is told late (V §4.4) | yes | `tests/vec/losses/losses.a68`, with the loss behind every call of the driver; `tests/vec/offer/lost.a68`, `lost_end.a68` and their kin. No card was lost for a test |
| operations of `ROWS` and sums of `PARALLEL` on devices (V §5.1 a) | yes | natively, through C and in the compiled session |
| bodies of `DPAR FOR` on devices (V §5.1 b) | yes | natively and in the compiled session; through C they stay on the host |
| loops proved to have independent iterations (V §5.1 c) | optional | such a loop runs on the host |
| the list, its selectors and the budgets (V §6.1.1 to §6.1.3, §6.4b) | yes | the tables of lists and of amounts in `make check-vec` |
| capabilities verified before use, square roots and the rounding to `SHORT REAL` among them (V §6.4) | yes | wrong arithmetic of a stand-in is found, and the host computes |
| a capability given by hand only takes away, in the facts found later too (V §6.4) | yes | `pa68devices --set` and the report say what is used and what is not |
| the table of the vector generators, a hint (V §6.4c) | yes | the same output with the table scrambled and without it |
| device code in an executable (V §6.5) | yes | PTX and OpenCL C, in native text with any `--vec` but `none` |
| arithmetic on devices (V §7) | yes | `REAL`, `SHORT REAL`, integers and bits; the other formats are the host's (V §10) |
| one shared memory over several devices (V §4.4a, §10) | not provided | storage lies with one device, and a loop takes copies to the others; it needs a scheduler for several cards |

#### `VEC` with no library of devices attached

With no library of devices attached `VEC` is `HEAP` on every engine (`tests/run/vec.a68`).

#### `VEC` with OpenCL's or CUDA's devices attached

With OpenCL's or CUDA's devices attached its storage lies where a scheduler of shared memory places it, and the
library's whole-row operations and the bodies of pure `DPAR FOR` loops run there (`doc/vec.md`, `doc/vec/bodies.md`).

Of several devices one holds `VEC` storage. An operation of the library or a loop goes to the one that is expected to be
done first, and a long loop may be divided among them (`doc/vec/bodies.md`, "A loop divided").

What no device computes yet, complex numbers and `**` with a real exponent among it, is in V §10.

#### The words of a list of devices (V §6.1)

| Construct | Status | Where a program meets it |
|---|---|---|
| a list that names no library, or that holds the reserved selector `:hmm` (V §6.1.6, §9.1) | yes | `--vec` ends with status 2, `PA68_VEC` attaches nothing and says so in the report: one table of lists in `make check-vec` |
| `verify` (V §6.1.4, §6.1.5) | yes | a line at the end of the program says how many computations were compared, and one before it tells each difference: wrong values from simulated devices and from the stand-ins for the drivers in `make check-vec` |

#### A `VEC` name, the warning and the word

The scope, the warning and the refusal are the same with devices and without.

- A VEC name has the heap's scope (`fail_vec_scope.a68`).
- `W-vec` is told where no part of the value could lie with a device.
- The declaration of `VEC` as a mode indication is `E-SYN-53`.

### `PURE PROC` and `FUT` in the mode system

| Construct | Status | Where a program meets it |
|---|---|---|
| `PURE PROC` and `FUT` in the mode system: equivalence, well-formedness, placement (Foundation §2.13.1 to §2.13.3) | yes | below |
| the declarer after `FUT` and the declarers of `PURE PROC` formal in every context (Foundation §2.13.1, Amendment 4) | yes | below |
| relaxing in strong positions only, no coercion into `PURE PROC`, none out of `FUT` (Foundation §2.13.4) | yes | `E-MODE-3`; `f + 1.0` of a future is `E-MODE-127` |
| a routine text qualified in every local strong position of a `PURE PROC` mode (Foundation §2.13.4, §6.2, Amendments 8 and 9) | yes | `tests/run/text_positions.a68`, `tests/run/rowed_units.a68`; below |
| the identifier of an eligible standard routine qualified by its position (Foundation §6.3, Amendments 8 and 9) | yes | `tests/run/std_positions.a68`, `tests/run/fail_std_positions.a68`; every routine of the classification by `make check-purity`; below |
| the preference of a derivation without relaxing (Foundation §2.13.4.1) | yes | a pure routine unites into the `PURE PROC` constituent |
| the operator of a formula in three steps: every operand as it stands, one operand qualified, both (Foundation §2.13.4.1, Amendment 9) | yes | `tests/run/operand_steps.a68`; two operators that qualify different operands are `E-MODE-5` (`tests/run/fail_operand_ties.a68`); below |
| operator identification with qualified modes: no relaxing at a firm operand, relaxing in a strong alternative of a balanced operand (Foundation §2.13.5) | yes | the three applications of `APPLY` there come out as the section says |
| the reference-distinguished operator families (Foundation §2.13.5.1) | otherwise | no check of its own: the Report's independence (`E-ID-7`) and hiding leave it nothing to find; `E-PURE-4` is never told, and needs no test (Foundation §10.3.1; manifest 12) |

#### Where a routine text is qualified

The place counts, not what stands around the text in it:

- parentheses, the clause of a cast, every part of a choice clause, a unit before `EXIT` and one behind it;
- a unit of a `DPAR`, the body of a `DPAR FOR`, the clause of `ASYNC`;
- a balanced operand, where another alternative supplies the `PURE PROC` mode firmly;
- a text that is rowed: what is rowed is a strong coercee (RR 6.6.1.a). What is united is a meek one (6.4.1.a), so a
  union qualifies nothing.

#### Where a text stays an ordinary one

A derivation that takes the text as it stands comes first.

So an operator with a `PROC` operand is identified before one with a `PURE PROC` operand, whatever their ranges. The text
is then not held to purity.

#### Standard routines by their names

- The routine is known by its declaration: a unit of the standard environment declares it, and the classification
  (`doc/purity.md`) has it as eligible. That holds in a session, in a module and in one compiled apart.
- The places are those of a routine text, a unit that is rowed among them.
- The message of `E-MODE-3` says which condition an identifier fails.

#### The three steps for an operator

A routine text and the name of a standard routine are treated alike.

- An operator that takes every operand as it stands is identified first, in whatever range it is declared.
- Then comes one that needs one operand qualified, then one that needs both. Within a step the nearer range decides.
- Where one operator needs the first operand qualified and another the second, neither is admitted: `E-MODE-5`, in
  whatever ranges, also beside an operator that takes both qualified.
- An operator that a nearer one hides (RR 7.2.1.a) takes part in no step.

`make check-qualify` compares generated cases with a model of the rule.

#### Modes of futures that are refused

| Mode | Code |
|---|---|
| `MODE F = FUT F` | `E-MODE-2` |
| `FUT REF INT` | `E-MODE-1` |
| `FUT VOID` | `E-EFF-8` |

The last two are told at the declarer (`tests/run/fail_fut_codes.a68`).

#### Deflexing behind `FUT` and in `PURE PROC`

The mode after `FUT` and the parameters and the yield of a `PURE PROC` are deflexed in the mode table, as those of a
`PROC`: `FUT STRING` is `FUT [] CHAR`.

#### Bounds and `FLEX` in formal declarers

- Bounds or `FLEX` after `FUT` are `E-SYN-55` in every position, a variable declaration and a generator included
  (`tests/run/fail_fut_declarers.a68`, `fut_declarers.a68`).
- `FLEX` in a formal declarer of a `PROC` or a `PURE PROC`, and anywhere else, is `E-MODE-137` (RR 4.6.1.b, g;
  `tests/run/fail_formal_flex.a68`).

### Futures

| Construct | Status | Where a program meets it |
|---|---|---|
| `SKIP` in a `FUT` position, the initial content of a `FUT` variable: a completed future (Foundation §2.13.6) | yes | below |
| transput of a value with `FUT` or `PURE PROC` in its mode (Foundation §2.13.7) | yes | `E-MODE-4` |
| the scope of a future: the newest scope among what it captures; its result checked when it is published (Foundation §2.13.8) | yes | `F-scope`; a routine made inside the body over a value the body holds is `F-scope` as the result |
| `ASYNC`, `FUT`, `AWAIT` (Foundation §5.8, §5.9) | yes | captures at initiation; `AWAIT` twice yields one value |
| the clause after `ASYNC`: any enclosed clause, strong in the mode of the future's value, the whole of it the body (Foundation §1.6, §5.8, Amendment 9) | yes | `tests/run/async_clauses.a68`, `tests/run/async_enquiry.a68`, `tests/run/fail_async_clauses.a68`; below |
| the cancellation of a future that nothing can reach (Foundation §8.6 b) | chosen | the native and the interactive engine stop such a future; through C, and with `PA68_GC=off`, it runs until it ends or the program does (`doc/cabi/tasks.md`, “Futures that nothing reaches”); a program can tell only by the time it takes |
| shutdown: running and pending futures cancelled, their failures dropped (Foundation §8.9) | yes | a failure of a future nobody awaited is dropped without a word, also with several workers |
| the abandoned failures listed under `PA68_DIAGNOSTICS=verbose` (Foundation §8.9: an implementation may; O-3.5) | excluded | not in 1.0: the variable is not read, `W-abandoned-failure` is never issued |

#### Which clause may stand after `ASYNC`

- A closed clause, a conditional, a case and a conformity clause, a display and a vacuum, in the brief and in the bold
  style, a `DPAR` and a `DPAR FOR`.
- An access clause that invokes nothing (M §7.1; `tests/run/async_access.a68`).

| Refused after `ASYNC` | Code |
|---|---|
| a loop clause | `E-MODE-110`: it is void |
| a parallel clause | `E-MODE-110` and `E-EFF-5` |
| two units or more where the mode is neither a row nor a structure | `E-MODE-130` |
| an access clause that invokes a module | `E-EFF-9` |
| every clause where the `ASYNC` is voided | `E-EFF-7` |

#### The enquiry of such a clause

The enquiry of a choice, the units of a display and the `FROM`, `BY` and `TO` of a `DPAR FOR` belong to the body. What
they apply is captured when the future is made.

A failure in them is the future's, and is met where the future is awaited (`tests/run/fail_async_enquiry.a68`).

#### A future that nobody gave a computation

A future without a computation may be held, assigned, handed on and captured. `AWAIT` of it fails at once, without a
task and without a wait, with `F-undefined-value` ("awaiting an undefined future"), on every engine.

The value it is completed with is undefined, and PA/68 detects it (manifest 7).

The tests are `tests/run/fail_await_*.a68` and `tests/run/future_skip.a68`.

### Deterministic bodies

| Construct | Status | Where a program meets it |
|---|---|---|
| `DPAR` (Foundation §5.5): a row, of any number of dimensions, or a structure by the mode required, children by index | yes | in a void position `E-EFF-7`; units whose rows differ in their bounds are `F-bounds`, as in a display (`tests/run/dpar_matrix.a68`) |
| the brackets of a `DPAR`: `BEGIN` and `END` as well as the round ones (Foundation §1.6, Amendment 9) | yes | `tests/run/dpar_pack.a68`; one unit is `E-SYN-57` in both |
| `DPAR FOR` (Foundation §5.6): a row `[1 : n]` | yes | where a row of two or more dimensions is required `E-EFF-7`, without `TO` `E-SYN-36`, with `WHILE` `E-SYN-37`, a zero step `F-loop-step` |
| `DPAR`, `DPAR FOR` and `ASYNC` in strong positions only (Foundation §1.6, §5.3.4) | yes | elsewhere `E-EFF-7`, once, at the construct (`tests/run/fail_strong_only.a68`); accepted where a balance makes the position strong (`tests/run/strong_by_balance.a68`) |
| `SNAPSHOT`, the capture rules C1 to C6 and the explicit capture list (Foundation §5.3) | yes | `E-CAP-1` to `E-CAP-5`, `E-EFF-1` |
| the static prohibition list (Foundation §5.3.4) | yes | `E-CAP-1` to `E-CAP-5`, `E-EFF-1` to `E-EFF-8` (`tests/effects/rejected.a68`) |
| the least failing index decides, later children may be cancelled (Foundation §5.11.2) | yes | the failure names its task path (`main/DPAR@...[1]`) |
| propagation through `AWAIT` (Foundation §5.11.3) | yes | a note `propagated through AWAIT` behind the failure |
| the deterministic primitive set (Foundation §5.12.1) | yes | a routine outside it in a body is `E-EFF-4`, an operator `E-CAP-4` |
| a mode declared outside an `ASYNC` clause or a pure routine text whose bound is elaborated as a routine, applied inside it | excluded | not in 1.0: `E-EFF-100` (below) |
| the floating-point policy (Foundation §5.12.3; manifest 9) | yes | no contraction, no reassociation; the same bits on every engine (`make check-fp`) |
| dynamic isolation (Foundation §5.14) | optional | no isolation check: `F-isolation` is never issued |
| logical task paths and failure reports (Foundation §8.8; O-3) | yes | `FILE:LINE:COLUMN: error F-...: ... in task main/DPAR FOR@...[2]` |

#### Bounds that are elaborated as a routine

A bound is elaborated as a routine where it declares, loops, generates locally, holds a routine text or applies its own
mode again.

- Applied inside an `ASYNC` clause or a pure routine text, a mode declared outside it with such a bound is `E-EFF-100`
  (`tests/run/fail_bound_body.a68`).
- In a unit of a `DPAR` and the body of a `DPAR FOR` such a bound runs, over the frame of the creator, which waits
  (`tests/run/bound_in_bodies.a68`).

### Pure routines

| Construct | Status | Where a program meets it |
|---|---|---|
| the pure routine text: permitted dependencies, closure creation, recursive groups (Foundation §6.2) | yes | `E-PURE-1` to `E-PURE-3`; a pure routine holds the values it was made with; a group is one defining list, each member the pure routine text itself (one that is called there is none: `E-PURE-3`, `tests/run/fail_pure_called_group.a68`) |
| `PURE OP` (Foundation §6.3) | yes | its source is a routine text, with a plan or without: `E-MODE-152`, `E-MODE-147` |
| imported interfaces: qualified modes, pure operations, readiness, frozen closures, the profile, trust (Foundation §6.3) | yes | below |

#### What an interface tells of purity

A module compiled apart is read through its interface.

- `PURE` and `FUT` stand in its declarers, the profile in its head.
- Readiness and frozen closures are rules of the facility.
- Whether a purity was checked or is the programmer's word (`NEST PURE C`) stands beside the name.

---

## 8. Modules (Companion M; Foundation §4.10)

### Declarations, preludes and postludes

| Construct | Status | Where a program meets it |
|---|---|---|
| module declarations in packets and in any range, joined definitions, preludes and postludes (M §3.1 to §3.3) | yes | |
| a declaration in a module's postlude, or units separated by commas in its prelude or its postlude (`E-MOD-6`, LB 4.9.1.e, f) | yes | `E-MOD-6` (`tests/mod/fail_postlude_series.a68`) |
| a label or a completer directly in a module's prelude or postlude (`E-SYN-54`, Foundation §4.10, Amendment 4; LB 4.9.1.e, f) | yes | `E-SYN-54` (`tests/mod/fail_module_labels.a68`); a clause or a routine text in either keeps the Report's (`tests/mod/module_clause_labels.a68`) |
| a program with more than one particular program (`E-MOD-11`) | yes | a particular program given with `--prelude` beside the program is `E-MOD-11`; a compilation whose last unit is a module has none, and is a module compiled for itself (spec/modules.md 10) |
| a module declared in a range of an input of a session, or of a module compiled for itself | excluded | not in 1.0: `E-MOD-15`; a module in a file is found from both |

### Invocation and revocation

| Construct | Status | Where a program meets it |
|---|---|---|
| invocation by access clauses and revocation behind them, also in routines and loops, with storage of its own every time (M §3.4) | yes | an access clause in a routine invokes at every call |
| `fin`, and `PR stop: revoke PR` in the particular program (M §3.4 (8)) | chosen | a jump to `stop` elaborates no postlude, one to `fin` does, and so does `stop` where the program has the pragmat |
| an access clause that invokes in a constituent of a parallel clause, or directly in a format text or in a bound | excluded | not in 1.0: `E-MOD-14` (below) |
| a mode of a module elaborated at every invocation whose bound is elaborated as a routine (section 7), applied in the text of another such module | excluded | not in 1.0: `E-MOD-14`; applied in the module's own text or in a clause that accesses the module it runs (`tests/mod/stack_bound_handed.a68`) |

#### The ways out of `E-MOD-14`

An access clause around, or a routine that holds the clause, is the way out.

In a format text or a bound a routine text, a loop or a label between is enough (`tests/mod/invoke_behind.a68`).

### Scopes

| Construct | Status | Where a program meets it |
|---|---|---|
| the requirement of M §3.4 (5) for a module elaborated at every invocation | yes | `F-scope` |
| the requirement of M §3.4 (5) for a module whose storage is laid out for the run | yes | `F-scope`, and `W-scope` where the compiler sees it: `REF INT r = ACCESS Purse (coins)` (`tests/mod/fail_static_yield.a68`); the storage itself lives for the run |
| the scope of a routine text over what the modules of its access clause declare (M §3.4 (5); LB 3.6.2.a) | otherwise | below |
| the invocations of one access clause, those its heads make included, have one scope (LB 3.6.2.c, p. 34) | otherwise | below |

#### A routine or format text over what the modules declare

Where a routine text is a value, it has the scope of the newest invocation among the modules whose declarations it
applies. So a module may keep it for its postlude (`tests/mod/text_scope.a68`).

One in the text of a module that is elaborated at every invocation, over what that module takes from the module it
accesses, has the scope of the invocation of the module whose text it is.

Kept longer than that invocation, such a routine text is `F-scope` (spec/modules.md 10).

A format text has the scope of the place it stands in. So kept by a module elaborated at every invocation it is
`F-scope`, where the static form runs it (spec/modules.md 10, `ROADMAP.md`).

#### The invocations of one clause

| The modules are | Scope |
|---|---|
| laid out for the run | one, as LB says: a routine of one module kept by another (`tests/mod/static_one_scope.a68`) |
| elaborated at every invocation | each is newer than those before it, and that is `F-scope` (`tests/mod/fail_stack_one_scope.a68`) |

The reason: each invocation lives in the frames of the one before, and memory safety needs the order (spec/modules.md
11).

The form of a module is decided by the whole program: one access clause elsewhere that invokes a module in a routine
puts it and the modules invoked with it on the stack.

### Visibility and names

| Construct | Status | Where a program meets it |
|---|---|---|
| `PUB`, revelations, `PUB MODULE`, `ACCESS PUB` (M §3.2, §3.5, §4.1, §4.2) | yes | `PUB` where nothing can be publicized is `E-MOD-7`; two revealed declarations that are not independent `E-MOD-3` |
| modules found by their names (M §6; spec/modules.md 10) | chosen | `name.a68` beside the program, in a directory of `-I`, in the installation's library, and in the other directories `doc/options.md` names; none found is `E-MOD-2` |
| a module indication that two places of the search path declare (M §6.3) | yes | the first file on the search path that declares the module, an interface before a source (M 10.1); so a program's copy stands before the library's; `E-MOD-12` is told for two packets of a program and twice in a range |
| selective import (M §4.3) | not provided | `ACCESS M [x]` is a syntax error (`E-SYN-23`); `E-MOD-4` is never issued. Meanwhile a program declares its own names inside the access clause (`doc/libraries.md`) |
| an access clause naming the standard environment | otherwise | `ACCESS STANDARD` is `E-MOD-18`: its declarations are seen everywhere |
| a module hidden by a mode, an operator or a priority of a range around the access clause | yes | `E-MOD-19` |

### Profiles, trust and other packets

| Construct | Status | Where a program meets it |
|---|---|---|
| profiles across modules (M §4.5; Foundation §1.7, Amendment 6) | yes | the profile is the program's alone, and a module is extended-profile text in every program; a program of the Report profile accesses no module, so `E-MOD-5` is never issued |
| the words of the facility reserved only where the facility is enabled (M §1.3) | yes | with `--report` they are the program's own; without it `MODE DEF = INT` is `E-MOD-1` |
| an option that refuses trusted contracts, imposed interfaces, the module map (M §5.3, §5.4, §6.2) | excluded | not in 1.0: `E-MOD-10` is never issued, `--modules-map` is an unknown switch (status 2) |
| holes for ALGOL 68 text, stuffing packets, definition module packets, `EGG` (M §6.4) | excluded | `EGG` is an ordinary bold word |

Interfaces, their digests and the mark of trust are there (section 7, and separate compilation in section 10).

---

## 9. The foreign interface (Companion F)

Companion F is a revision candidate: its rules have been held against the engines one by one. F §1.5 says what of it is
a promise, which refusals may be lifted, and what is described only.

### Functions, objects and marks

| Construct | Status | Where a program meets it |
|---|---|---|
| C functions as routines (`NEST C "name"`), scalars, structures, names and rows of one dimension as parameters, on every engine (F §2, §3) | yes | `tests/run/foreign.a68`; a mode with no C type is `E-FFI-2` |
| C objects (`NEST C "optind"`, `NEST C "&optind"`) and `FOREIGN` (F §2.1, §4.3) | yes | `tests/ffi/objects.a68` |
| the marks `PURE` and `BLOCKING` (F §5.2, §5.3) | yes | `E-FFI-4` to `E-FFI-6`, `E-FFI-11`, `E-FFI-12`; a function marked `PURE` is called in deterministic bodies on the programmer's word |
| link pragmats (F §7) | yes | `PR link "m" PR`; a malformed one is `E-FFI-10` |
| routines as parameters of a C function (callbacks, F §4.4): for the length of the call, durable until they are released, called on the calling thread and on others | yes | `tests/ffi/callbacks.a68`, `callbacks_durable.a68`, `callbacks_threads.a68`; a jump, a failure or a stop leaves once C has returned |

### Bytes, intrinsics and faults

| Construct | Status | Where a program meets it |
|---|---|---|
| the padding a C function sees is zero; what it writes into a value it was given is lost | chosen | `tests/ffi/padding.a68`, `tests/ffi/written.a68` |
| intrinsics (`NEST PA68`) outside the units of the standard environment | yes | `E-FFI-8`, but for `callback` and `release callback`, which a program declares for itself (F §4.4) |
| an unknown intrinsic name inside those units (F §12.2) | yes | a failure where it is reached, not a refusal |
| the intrinsics `callback`, `release callback`, `stdin`, `stdout`, `stderr` and `errno` (F §6.1) | yes | a program declares the first two (F §6.2); the others are identifiers under `--gnu` |
| the diagnostic of a fault inside a C function, with the position of the call (F §5.5) | yes | `E-RT-2` behind the program's output, on every engine; the process ends by the fault's own signal |
| C's `errno` read behind a call, by a routine of the library (F §5.5) | yes | `c_errno` of the module `CTEXTS`; `clear_c_errno` and `c_error_text` beside it (below) |

#### `errno`

The intrinsic `errno` serves the GNU compatibility prelude, whose identifier `errno` it is under `--gnu`. It yields the
last error of the runtime's own calls of the system, not C's. In PA/68's dialect no program names it (`E-FFI-8`).

C's own is read by `c_errno`, on every engine. It holds from the return of the call to the next call of a C function, to
transput or to a wait (`spec/foreign_interface.md` §12.24).

### What has no mapping

| Construct | Status | Where a program meets it |
|---|---|---|
| variadic C functions | excluded | F has no mapping for them: a hole's mode fixes the parameters. A hole of a fixed mode onto such a function is outside F's contract: a real argument may arrive wrong |
| a structure with a flexible array member (C99 6.7.2.1) | excluded | a structure's row field has no C type (`E-FFI-2`), and a row without bounds is no field of a mode declaration (section 2) |

A C function sees a row as a parameter (its elements, number and stride) or behind `REF`.

---

## 10. The tools and the observability companion (spec/observability.md)

### Diagnostics, statuses and checks

| Construct | Status | Where a program meets it |
|---|---|---|
| diagnostics as `FILE:LINE:COLUMN: error CODE: MESSAGE`, codes per family (O-2.1, O-2.4) | yes | `doc/diagnostics.md`, held to the sources by `make check-codes`; from the release 1.0.0-beta.1 on every code keeps its meaning, its class and its number (`tests/codes.frozen`) |
| the tests that Foundation §10.3 lists for Amendments 2 to 9, Amendment 1's rule of Foundation §4.3 and category 4 of Foundation §10.4 (Foundation §10.2: requirements linked to their tests) | yes | `doc/testlists.md`, a row an item (below) |
| the statuses 0 to 3 and 70 to 72 (O-3.4) | yes | `doc/options.md`; the tools that dump a pass end with 3 where a text is refused, and a fault of the compiler's verifier is 70 |
| the check set: `bounds`, `overflow`, `real` (O-4.1) | otherwise | those three names (below) |
| the standard environment given with an option of its own | chosen | `--standard`; a unit of the standard environment given with `--prelude` is `E-MOD-16` |

#### The Foundation's tests

`doc/testlists.md`, with `doc/testlists/callbacks.md` and `doc/testlists/extensions.md`, is held to the tests and to the targets that run them by
`make check-testlists`.

The items no test can hold in PA/68, and where a test pins what differs from the Foundation's words, stand there as
findings for the owner.

#### The names of the checks

Three checks have names: `--check`, `PR check LIST PR`.

The scope, nil, undefined-value and assertion checks of O-4.1 are always on and have no names: `--check=nil` is refused.
There is no isolation check (section 7).

### Records, dumps and debug information

| Construct | Status | Where a program meets it |
|---|---|---|
| a record in every artifact, asked with `--pa68-record`, and compared (O-4.2) | yes | `PROGRAM --pa68-record`, `pa68nc --pa68-record FILE`; `E-MOD-23` (`tests/sep/record/run.sh`; below) |
| a dump of every stage, by a tool of its own (O-5.1 to O-5.3) | yes | `pa68lex`, `pa68skel`, `pa68parse`, `pa68modes`, `pa68ident`, `pa68coerce`, `pa68scope`, `pa68effects`, `pa68ir`; the C text by `pa68c` |
| in the `coerced` dump the strengths and the balancing productions, in the `ir` dump the sharing classification and the effect class (O-5.3) | excluded | not in 1.0: the dumps show the coercions and the instructions without them |
| the language code of the debug information, `#line` directives in the C text; for native programs the entities of the constructs, and the package for gdb (O-7) | otherwise | with `-g`: in the native text the entities but for the values of `FORMAT`, `FILE` and `CHANNEL` modes; in the C text the directives alone (`doc/native/debugging.md`) |
| the variables of a program compiled through C and of a session in the debug information, ALGOL 68 expressions in gdb (O-7.2, O-7.3) | excluded | not in 1.0: through C a debugger shows the names of the C text, and gdb takes expressions in C syntax |

#### What an artifact records

| Artifact | What it records |
|---|---|
| an object, an executable | the record, in the section `pa68_record`; its kind, its engine, its libraries and the C functions taken for pure, in the section `.pa68` |
| an interface | the record of its object, in its header |

The record names the manifest version, the profile, the memory-model mode, the checks, the selection of dynamic isolation,
the engine, and whether the optimiser has run.

`--pa68-record` is a switch of `pa68nc` and `pa68cc`. To every other tool it is unknown (status 2).

An installation's `pa68run` and `pa68i` are programs of PA/68 themselves: given the word alone, they answer with their own
record.

### Sessions and separate compilation

| Construct | Status | Where a program meets it |
|---|---|---|
| the interactive engine (Foundation §7.4) | yes | `pa68i`, interpreting or compiled (`--native`): an input is one declaration or one unit, the value of a unit is shown; what it declares is as old as the heap, `PUB` in it is `E-MOD-7` (`doc/repl.md`) |
| separate compilation, interface files (Foundation §4.10, §6.3; M §5) | yes | a prelude packet of one module is compiled for linking with its interface and digest (`pa68c --module`, `pa68nc -c`, `pa68cc -c`; `E-MOD-9`; spec/modules.md 10.1) |

#### Two limits of separate compilation

Neither is lifted in 1.0. A module compiled for linking

- cannot be accessed where every call of a routine would invoke it (`E-MOD-14`);
- cannot publicize a module (`E-MOD-21`).

### What is excluded

| Construct | Status | Where a program meets it |
|---|---|---|
| diagnostics as JSON (`--diagnostics=json`), `-Werror`, `PA68_DIAGNOSTICS`, recording and replay (`PA68_REPLAY`; O-2.5, O-6) | excluded | not in 1.0: the switches are unknown (status 2), the variables are not read (a failure is a line of text under `PA68_DIAGNOSTICS=json`); `E-RT-1` is never issued |
| the scheduler's seed and forced suspension, exploration, explained parallelization, traces (O-6, O-8) | excluded | not in 1.0: no construct of the language; the switches are unknown (status 2), the variables are not read |

---

## 11. Limits of single engines

### The reference interpreter of the first stage

| Limit | Where a program meets it |
|---|---|
| `LONG REAL` and `LONG COMPL` in binary64, and the long double of a C function rounded to it | manifest 12; from the second stage on the format is FP80, as in the compiled engines |
| bounds, subscripts and numbers of elements in 32 bits | `F-implementation` beyond them (manifest 10); a row `[max int : - max int]` among them |
| the mathematical functions but `sqrt` are the C library's | manifest 12; from the second stage on they are PA/68's own, as in the compiled engines |
| the memory exhausted ends the interpreter with its host's abort ("Virtual memory exhausted"), not with `F-resource-exhaustion` (the depth of its calls does) | manifest 10 |
| what a run allocates is kept until it ends | a long program runs out of memory there first: the MC Test Set's `simp06` and `smio10` are not run there (`tests/mcts/expect.txt`) |

### The other engines

| Limit | Engine | Where a program meets it |
|---|---|---|
| a recursion without an end takes the system's memory before it ends | the interactive engine | the MC Test Set's `oper05` |
| what a program takes from the heap is kept until it ends: no collector (Foundation §8.3, §8.4) | programs compiled through C (`pa68cc`, `pa68crun`) | below |
| the arguments of a C function: six integral and eight real ones in registers and thirty-two words beyond them | the reference interpreter | `F-implementation`, status 70 (F §12); the compiled engines take any number |

#### No collector through C

That nothing is collected in a program compiled through C is a limit of that engine, by decision (`doc/differences.md`).
The native engine, the interactive engine and the interpreter from the second stage on collect.

---

## 12. The MC ALGOL 68 Test Set

Grune's Revised MC ALGOL 68 Test Set (version 3.1, 190 programs) is available through https://www.algol68.org.

`make check-mcts` runs it on three engines against `tests/mcts/expect.txt`, where the workspace has the file.

### What the programs come to

| Outcome | Programs |
|---|---|
| run with an output judged right | 117 |
| run with an output that is only compared between the engines (`stow08`) | 1 |
| refused | 43 |
| fail at run time | 25 |
| not run | 4 |

Every outcome there has its reason in the table.

### The failures

The failures are the Report's undefined situations with PA/68's classes (section 5). Among them are

- two programs that assign a routine over the outermost range to a heap name;
- two that keep a name generated in an operand or a bound (manifest 7).

### The programs not run

- One runs until the machine gives up.
- Three write until the line of the standard output ends (section 4).

### The marks

Four marks name an engine that does something else, each a limit of section 11: `oper05`, `simp06`, `smio10`, `stow08`.
