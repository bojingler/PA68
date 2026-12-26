# Observability, diagnostics and debugging — PA/68 Foundation companion

**Status:** Draft 0.1, companion to the Foundation Specification Release 1.3.

### Reading conventions

- §n.n is a section of the Foundation Specification, O-n.n one of this document.
- Normative terms are as in §0.8.
- Diagnostic codes are normative where this document or the Foundation says so. Message wording is never normative.
- Code examples use UPPER stropping.

### Contents

| Section | Subject | Parts |
|---|---|---|
| [O-1](#o-1-purpose-and-scope) | what the observable surface is, and what it concerns | |
| [O-2](#o-2-diagnostics) | the form of a diagnostic, severities, positions, codes, the machine-readable form | [O-2.1](#o-21-text-format), [O-2.2](#o-22-severities-and-exit-status), [O-2.3](#o-23-positions), [O-2.4](#o-24-code-families), [O-2.5](#o-25-machine-readable-form) |
| [O-3](#o-3-failure-outcome-reports) | the report of a failure, task paths, exit statuses, abandoned failures | [O-3.1](#o-31-layout), [O-3.2](#o-32-logical-task-path), [O-3.3](#o-33-program-failure-behaviour), [O-3.4](#o-34-exit-status-convention), [O-3.5](#o-35-abandoned-failures-at-shutdown) |
| [O-4](#o-4-runtime-checks-and-their-recording) | the check set, what an artifact records, assertions | [O-4.1](#o-41-check-set), [O-4.2](#o-42-recording-in-artifacts), [O-4.3](#o-43-assertions) |
| [O-5](#o-5-canonical-dumps) | the dumps of the stages, and the fixpoint | [O-5.1](#o-51-principle), [O-5.2](#o-52-the-token-dump), [O-5.3](#o-53-later-dumps), [O-5.4](#o-54-the-stage-ladder-fixpoint) |
| [O-6](#o-6-scheduler-controls-recording-and-exploration) | variables that control the scheduler, replay, exploration | [O-6.1](#o-61-controls), [O-6.2](#o-62-exhaustive-interleaving-exploration) |
| [O-7](#o-7-debug-information) | debug information and the debugger | [O-7.1](#o-71-format), [O-7.2](#o-72-mapping-of-constructs), [O-7.3](#o-73-debugger-support) |
| [O-8](#o-8-tracing-and-performance-diagnostics) | explained parallelization, event traces | [O-8.1](#o-81-parallelization-explanations), [O-8.2](#o-82-event-trace) |
| [O-9](#o-9-conformance-tests-implied-by-this-document) | the tests that this document asks for | |
| [O-10](#o-10-implementation-status) | what PA/68 provides, and what it does not | |

---

## O-1 Purpose and scope

This document fixes the **observable surface** of the PA/68 toolchain: how diagnostics, failure outcomes, dumps,
scheduler controls, debug information and traces look, and what every engine must agree on.

### Why it is fixed

The project premises require the debugging facilities to be formalised early, so that they enter the Foundation instead
of growing per engine.

### The tools and engines it concerns

Every execution engine of §7 (the reference interpreter, the ahead-of-time backends, the JIT) and every stage of the
bootstrap shall produce the observable surface defined here, bit for bit where this document says *identical*.

So differential validation (§10.7) can compare engines by their observable surface alone.

### What it leaves alone

Nothing in this document changes the meaning of a Report-profile program (§0.3). Everything observable here is

- outside the program: the compiler's output, environment variables, debug information; or
- the documented policy of an undefined situation (§0.7).

---

## O-2 Diagnostics

### O-2.1 Text format

A diagnostic is one line of the form

```text
file:line:column: severity CODE: message
```

| Part | What it is |
|---|---|
| `file` | the path as given to the toolchain |
| `line`, `column` | the position of the construct (O-2.3) |
| `severity` | `error`, `warning` or `note` |
| `CODE` | a stable diagnostic code (O-2.4), present on every error and warning |
| `message` | free text in one line, without a terminating full stop |

A `note` always follows an `error` or `warning` and elaborates it. It has no code of its own.

#### One shape for every tool, and lines beside it

The reference form is the one that `pa68lex` emits. All other tools shall emit the same shape.

Additional lines of context (source excerpt, caret) may follow a diagnostic when the output is a terminal. They shall
not be emitted when `--diagnostics=json` is selected (O-2.5).

A diagnostic emitted at run time (a failure outcome, O-3) appends the logical task path after the message, separated by
` in task `.

### O-2.2 Severities and exit status

| Severity | Meaning | Effect on the toolchain |
|---|---|---|
| `error` | the unit is rejected or the program has failed | no artifact is produced; exit status per O-3.4 |
| `warning` | accepted, but the construct is suspicious or implementation-dependent | artifact produced; `-Werror` promotes to `error` |
| `note` | additional information attached to the preceding diagnostic | none |

A warning shall never be the only way a conformance requirement is communicated: anything the Foundation says *shall be
rejected* is an `error`.

### O-2.3 Positions

Positions are 1-based `line:column`. A line ends at LF (code point 10). CR (13) is a blank.

The column counts **characters** (Unicode scalar values after the source decoding of the manifest), not bytes. A tab
counts as one character.

The position of a construct is the position of its first token, which is the position the lexer records as the token
start.

The position of a token that spans lines (a tag containing a newline, a comment) is its start.

#### Attribution

Every stage shall carry the source attribution of §7.1, so that any diagnostic, dump entry or failure can name the
originating token.

Generated or synthesised constructs (coercions inserted by §2.7, loop expansions of the bootstrap neutralizer) carry the
position of the construct that caused them.

### O-2.4 Code families

Codes have the form `E-FAMILY-n`.

#### The number of a code

- A code that a document of the specification gives has a number below 100 in its family.
- A new code of the implementation has a number from 100 on.
- Codes of the implementation that have a number below 100 keep it.
- A code keeps its meaning, its class and its number.

#### The families and their authority

| Family | Area | Authority |
|---|---|---|
| `E-LEX-n` | lexical analysis (unworthy character, unterminated denotation, bad radix, bad string break, malformed format text) | this document; `E-LEX-1` (Foundation §1.7) is retired and not used again (Amendment 6), `E-LEX-100` and above are implementation codes |
| `E-SYN-n` | syntax | this document |
| `E-ID-n` | identification (undeclared, multiply declared, priority) | this document |
| `E-MODE-n` | modes, coercions, balancing | Foundation §2 (normative), implementation codes from 100 |
| `E-SCOPE-n` | scope conditions (§2.10) | this document; none is given: a scope the compiler sees broken is `W-scope`, the run's failure `F-scope` |
| `E-IR-n` | the lowering and its verifier (faults of the compiler, behind no other error) | implementation codes |
| `E-CAP-n`, `E-EFF-n`, `E-PURE-n` | deterministic extensions | Foundation §5–6 (normative) |
| `E-MOD-n` | module facility, interfaces, collisions | modules companion |
| `E-FFI-n` | foreign interface | foreign interface companion |
| `E-BOOT-n` | bootstrap dialect restrictions (`doc/bootstrap.md`) | this document |
| `E-RT-n` | runtime diagnostics that are not failure outcomes (resource warnings, abandoned failures, a trap in a C function) | this document, companion F §5.5 (`E-RT-2`) |
| `W-name` | warnings | the table of the warnings below |
| `F-name` | failure outcomes, by their class (O-3) | Foundation §8.8 |

#### The warnings and their authority

Warnings carry a word in place of a number.

| Warning | Authority |
|---|---|
| `W-scope`, `W-conformity`, `W-separator` | this document |
| `W-stack`, `W-before` | Companion M |
| `W-vec` | the document on `VEC` |
| `W-pragmat` | the manifest |
| any other | an implementation code |

#### The warnings of this document

| Warning | What it tells |
|---|---|
| `W-scope` | a scope condition of the Report that is checked statically and may be violated at run time |
| `W-conformity` | a conformity clause without an `OUT` part names no alternative for a constituent of its union |
| `W-separator` | a semicolon stands before the closing symbol of a clause, with no unit behind it (RR 3.2.1.b) |

Where `W-conformity` is told, the clause yields `SKIP` for a value of that constituent (RR 3.4.2): an undefined value
where one is expected, and nothing in a void position. `OUT SKIP` states that the omission is meant.

Where `W-separator` is told, the semicolon is taken as if it were not there.

#### Rules for codes

- A code, once published in a release, is never reused for a different condition. It may be retired.
- Numbers below 100 in a Foundation-governed family are reserved for the Foundation.
- The traceability matrix (§10.2) lists every code with its positive and negative tests.

### O-2.5 Machine-readable form

With `--diagnostics=json` each diagnostic is one JSON object per line:

```text
{"file":"x.a68","line":12,"column":7,"severity":"error","code":"E-MODE-5","message":"...",
 "task":"main/DPAR@x.a68:30:5[2]","notes":[{"file":"x.a68","line":9,"column":3,"message":"..."}]}
```

Keys are fixed and in this order. `task` and `notes` are omitted when empty.

The same form is produced by the runtime for failure outcomes when the environment variable `PA68_DIAGNOSTICS` is
`json`.

---

## O-3 Failure outcome reports

### O-3.1 Layout

A failure outcome (§5.11.1) that becomes a program failure (§8.8) is reported on the standard error file as one
diagnostic followed by notes:

```text
prog.a68:41:12: error F-bounds: index 11 outside bounds [1 : 10] in task main/DPAR FOR@prog.a68:38:5[11]
prog.a68:55:7: note: propagated through AWAIT
prog.a68:60:3: note: propagated through AWAIT
```

#### The code

The code of a failure is `F-` followed by the failure class of the manifest (Foundation §0.7). The classes are

- `bounds`, `scope`, `nil dereference`, `undefined value`;
- `integral overflow`, `real exception`, `division by zero`;
- `loop step`, `deadlock`, `resource exhaustion`, `implementation`;
- `transput`, `event not mended`;
- `isolation` (§5.14) and `assertion` (O-4.3).

Blanks in a class name become hyphens in the code: `integral overflow` is written `F-integral-overflow`.

#### The other fields, and equivalent reports

The position is the **origin position**. The task is the **origin task path** (O-3.2).

Each `AWAIT` of the **propagation trace** (§5.11.3) is one `note`, in propagation order.

An `AWAIT` that the outcome passes again in a row (a recursion through futures) is one note with the count, `(N times)`.

The message of a failure is the implementation message, which is informative (§5.11.1).

Two reports describe equivalent failure outcomes iff code, origin position and origin task path coincide (§5.11.1).
Determinism tests (§10.9) compare exactly these three fields.

### O-3.2 Logical task path

The logical task path (§8.8) is written as a path from the user task to the failing task:

```text
main[/construct@file:line:column[index]]...
```

| `construct` | `index` |
|---|---|
| `PAR`, `DPAR` | the constituent number, in source order |
| `DPAR FOR` | the iteration ordinal |
| `ASYNC` | absent: the creation position identifies it |

The path is the only task identity ever shown. Worker numbers, thread identifiers and addresses are never part of a
report.

#### A long path

A path longer than 2000 characters is written as its first 2000 characters followed by `...`, on every engine. What is
compared is the written form.

### O-3.3 Program failure behaviour

On a program failure the runtime shall (§8.8, §4.3)

- stop starting tasks;
- terminate all logical tasks at their next cancellation point;
- complete pending output on the standard files, so that already written output is not lost;
- emit the report of O-3.1;
- then terminate with the exit status of O-3.4.

Output written after the failing action by other tasks, before they reach a cancellation point, may or may not appear.
Tests shall not depend on it.

### O-3.4 Exit status convention

| Status | Meaning |
|---|---|
| 0 | the user task completed its particular postlude, or `posix exit (0)` |
| 1 | program failure (a failure outcome reached Report code, §8.8) |
| 2 | usage error of a tool (bad command line), or a program terminated by an uncaught usage condition in the standard prelude |
| 3 | compilation rejected the unit (diagnostics with severity `error`) |
| 70 | internal error of the toolchain or runtime (failure class `implementation`) |
| 71 | resource exhaustion (failure class `resource exhaustion`) |
| 72 | deadlock (failure class `deadlock`) |
| none: ended by a signal | a trap in a C function (`E-RT-2`, companion F §5.5), or a signal that was sent; a shell shows 128 and the signal's number |
| other | chosen by the program through `posix exit` / the system prelude |

#### Why these

0 to 3 are the statuses scripts test for, and match common compiler practice.

70 to 72 follow the BSD `sysexits.h` range (64 to 78). That range is reserved by convention, and therefore unlikely to
collide with statuses a program chooses itself.

`deadlock` and `resource exhaustion` are separated because the scheduler matrix (§10.5) classifies them differently
(categories 4 and 5 of §10.4), and must distinguish them without parsing messages.

### O-3.5 Abandoned failures at shutdown

At program termination (§8.9) failures retained by futures that were never awaited are discarded and are not program
failures.

When `PA68_DIAGNOSTICS` is `verbose`, each is listed once on standard error as

```text
prog.a68:70:9: warning W-abandoned-failure: F-bounds in task main/ASYNC@prog.a68:70:9 was never awaited
```

The exit status is unaffected.

---

## O-4 Runtime checks and their recording

### O-4.1 Check set

Dynamic checks are optional and explicit (§0.6). The check set is a subset of:

| Check | Detects | Failure class |
|---|---|---|
| `bounds` | subscript, trim and bounds-mismatch violations (§3.4) | `bounds` |
| `nil` | dereferencing `NIL` | `nil dereference` |
| `scope` | scope violations not proven statically (§2.10) | `scope` |
| `overflow` | integral overflow; real exceptions under the `trap` policy (§5.12.3) | `integral overflow`, `real exception` |
| `undefined` | use of storage initialised to the documented fixed pattern (§5.12.2) where detectable | `undefined value` |
| `isolation` | the dynamic isolation checks of §5.14 | `isolation` |
| `assert` | `assert` contracts (O-4.3) | `assertion` |

PA/68 switches `bounds`, `overflow` and `real` (the real exceptions under the `trap` policy). The other checks of the
set are made always and are no names of `--check`: a tool refuses them as any name it does not know.

`undefined` tells what the manifest lists in its section 7: a routine or a future that nobody gave is among it. Storage
that nobody has written holds the zero pattern of its mode. Reading it is no failure.

#### How checks are selected

Checks are selected per compilation unit

- by the pragmat `PR check bounds, no-overflow PR`; or
- by the option `--check=…`: a comma-separated list of names, `no-` prefixed names, `all` and `none`.

The pragmat, wherever it stands in a compilation's texts, is read after the option and holds for the whole compilation.

`bounds` covers subscripts, trims and the bounds comparison of a row assignation. It also covers the place in `ELEM`,
and the length of the row in `L bits pack` and of the string in `L bytes pack` (manifest §7).

#### Defaults, and what a disabled check means

The reference implementation enables everything. The compilers enable everything but `overflow`: integral overflow is a
defined wrap-around in PA/68 (manifest §7), and the check exists for debugging.

Disabling a check never makes a Report-undefined situation defined, but for integral overflow, which the manifest
defines. The program remains category 4 (§10.4).

### O-4.2 Recording in artifacts

Every artifact, that is every object, interface and program, shall say under what it was made, in a form the toolchain can
read back. The **record** is eight lines of text, a fact a line, in this order:

| Line | What it says |
|---|---|
| `record unit program`, `record unit module NAME` | what was compiled: a particular program, or a packet for linking |
| `record manifest NUMBER` | the version of the baseline manifest (§0.2) |
| `record profile extended`, `report` | the profile (§0.3); a module is extended-profile text and records that |
| `record memory-model SC-IA` | the memory-model mode (§4.4.5; manifest §8.2) |
| `record checks bounds,real` | the checks that are on, of those that have a name (O-4.1), or `none` |
| `record dynamic-isolation none` | the selection of dynamic isolation (§5.14) |
| `record engine native x86_64-linux-gnu` | the engine, `native` or `c`, and its target |
| `record optimised yes`, `no` | whether the optimiser has run; it has no levels |

One source and one set of switches make one record. It has no path, no time, no name of a user and no version of a tool.

#### Where the record stands

In an object and in a program it stands in the section `pa68_record`, a zero byte behind every line. A program has the
records of all its units, in the order of linking.

The section is loaded with the program, so `strip` leaves it. Its name is an identifier of C, because only then does the
linker tell a program where the section begins and ends.

In an interface the same lines stand in the header.

The runtime is part of an installation and no unit of a program. It has no record.

#### The answer of a program

A program that is given `--pa68-record` as its first and only argument prints its record and ends with status 0. Nothing
of it is elaborated.

Where the checks of its units differ, a last line says so: `the units have different checks`.

With another argument beside it the word belongs to the program, as every argument does.

#### Asking a file

`pa68nc --pa68-record FILE`, or `pa68cc` in its place, prints the record of an object, an interface or a program. The
program is not run.

An engine that makes no artifact has nothing to answer with. The switch is unknown to it, as to the tools that show a
pass.

An engine that PA/68 has built, as an installation's are, is a program of PA/68 itself: given the word alone, it prints
the record under which it was made.

#### Records that disagree

Linking units whose records disagree on the manifest version or the memory-model mode is an error, `E-MOD-23`. The
runtime they are linked with counts among them: it was made under the installation's.

- The wrappers ask every object of PA/68 that a link names. An object without a record agrees with none.
- A compilation asks every interface whose object is to be linked.
- An engine that runs the source which an interface holds asks nothing: it links nothing that was made elsewhere.

Disagreement on the check sets is permitted, and reported by `--pa68-record`.

### O-4.3 Assertions

The Report has no assertion construct. PA/68 provides the library-prelude procedure

```algol68 fragment
PROC assert = (BOOL condition) VOID: ...
```

It is available in both profiles through the library prelude of §4.9, which is the Foundation's hook for facilities
outside the Report.

A false condition is a failure of class `assertion` at the call position.

#### With the check disabled

When the `assert` check is disabled, calls that the compiler identifies as the library-prelude `assert` are not
elaborated at all, including their argument.

This is the documented semantics of the check level and is recorded in the artifact (O-4.2).

#### Why a procedure

The Report profile may not reserve additional bold words (§0.3). A procedure identifier can be hidden by an inner
declaration exactly as any library identifier can, so no Report-profile program changes meaning.

The bootstrap base supplies the same procedure for ga68.

A bold `ASSERT` unit is not introduced. Should one be wanted for the extended profile, it goes through Appendix B.

---

## O-5 Canonical dumps

### O-5.1 Principle

Every stage of the compiler has a tool that writes its result, a **dump**. A dump is deterministic, diffable text:

- stable ordering: source order, then declaration order;
- indices instead of addresses;
- no timestamps;
- no absolute paths: the file name is as given;
- no worker or thread identifiers.

Two runs of any engine on the same input with the same options produce identical dumps.

| Dump | Tool | What is written |
|---|---|---|
| `tokens` | `pa68lex` | the tokens (O-5.2) |
| `skeleton` | `pa68skel` | the bracket structure, and the indicants per range |
| `ast` | `pa68parse` | the tree |
| `modes` | `pa68modes` | the modes |
| `identified` | `pa68ident` | what every applied identifier, jump and operator identifies |
| `coerced` | `pa68coerce` | the annotated tree, with inserted coercions |
| `scopes` | `pa68scope` | the static scopes, and the checks that the program needs when it runs |
| `effects` | `pa68effects` | the deterministic bodies and the pure routine texts, with what they capture |
| `ir` | `pa68ir` | the intermediate representation |
| `c` | `pa68c` | for the C backend, its text |

### O-5.2 The token dump

The token dump is the format of `pa68lex` (`src/driver/pa68lex.a68`): one line per token, including the final `eof`
token,

```text
line:column kind |slice| =symbol
```

#### `kind`

The field `kind` is the token class name:

| Token | `kind` |
|---|---|
| a tag, a bold word that is not reserved | `tag`, `boldtag` |
| a denotation | `int`, `real`, `bits`, `char`, `string` |
| an operator, a pragmat, a bad token, the end | `operator`, `pragmat`, `bad`, `eof` |
| a special symbol | itself: `(`, `)`, `[`, `]`, `,`, `;`, `:`, `:=`, `=`, `\|`, `\|:` |
| `:=:`, `:/=:`, `@` | that of the bold word they stand for: `IS`, `ISNT`, `AT` |
| a format item | `$open`, `$close`, `$letter`, `$digits`, `$string`, `$sign`, `$point`, `$comma`, `$(`, `$)`, `$unit(`, `$unit)` |
| a reserved bold word | its upper-case spelling |

#### `|slice|` and `=symbol`

The field `|slice|` is the source text of the token verbatim. It is omitted for a token of length 0 (`eof`).

The field `=symbol` is the interned canonical spelling:

- tags without blanks and underscores;
- bold words in upper case;
- denotations without blanks;
- decoded string contents;
- pragmat text trimmed.

It is omitted when the token has no symbol.

#### A line of counts

`pa68lex --count` prints instead `file: N tokens, S symbols, D diagnostics`, with `N` excluding `eof`. Diagnostics go to
standard error in the form of O-2.1.

### O-5.3 Later dumps

Later dumps shall reference

- nodes by table index;
- modes by their canonical spelling (§2.3) or table index;
- positions by `line:column`.

The `coerced` dump shows every inserted coercion, so that coercion tests can be written against the dump. The `ir` dump
shows one instruction per line.

#### What the later dumps leave out

Not in release 1.0 are

- in the `coerced` dump the strength of a coercion and the balancing production that justified it (§2.6–2.7);
- in the `ir` dump the sharing classification (§4.4.4) and the effect class (§6.1) of an instruction.

### O-5.4 The stage ladder fixpoint

The bootstrap fixpoint of `doc/bootstrap.md` is **defined** as: for every source of the toolchain,

- the `ir` dump produced by stage 1 equals the `ir` dump produced by stage 2; and
- the generated C of stage 1 equals that of stage 2.

Equality is byte equality of the dumps.

---

## O-6 Scheduler controls, recording and exploration

### O-6.1 Controls

| Variable | Meaning |
|---|---|
| `PA68_WORKERS=n` | number of worker threads (default: documented in the manifest, typically the hardware thread count); `1` is a conforming configuration (§5.5, §8.2) |
| `PA68_SEED=n` | seed of every randomised scheduler decision (stealing order, suspension choices); the same seed with the same worker count reproduces the schedule of the reference engine exactly, and of the production runtime where it is deterministic |
| `PA68_SUSPEND=p` | forced suspension probability in percent at synchronization points (`UP`, `DOWN`, joins, `AWAIT`) and cancellation points (§8.6), for stress testing |
| `PA68_TRACE=file` | record every scheduling decision and task event (O-8.2) to `file` |
| `PA68_REPLAY=file` | the reference engine replays the recorded schedule; a divergence (the program takes a different action than recorded) is an `E-RT-1` error naming the first divergent event |
| `PA68_DIAGNOSTICS=text\|json\|verbose` | report form (O-2.5, O-3.5) |

None of these variables may change the result of a category-1 or category-3 program (§0.5, §10.4). The determinism tests
of §10.9 run the full matrix over them.

### O-6.2 Exhaustive interleaving exploration

The reference engine offers `pa68 run --explore[=bound] prog.a68`. It enumerates the interleavings of the inseparable
actions I1–I6 (§4.4.2) of all logical tasks of a Report program under SC-IA (§4.4.3).

It reports the **set of distinct observable outcomes**: standard output, exit status and, for failures, code and origin
per O-3.1.

#### Scheduling points, the bound and the output

Only actions on potentially shared locations and synchronization actions are scheduling points. Task-private actions are
executed atomically between them.

Partial-order reduction is permitted, but shall not change the outcome set.

`bound` limits the number of explored schedules. Exceeding it, or exceeding the time limit, reports the set as
incomplete. The default bound is recorded in the manifest.

One line per distinct outcome, `outcome k: status s, output <quoted>`, followed by one witness schedule in the
`PA68_TRACE` format (O-8.2) that can be replayed.

#### Tests of an outcome set

A category-2 test (§10.4) declares its permitted outcome set in a sibling `.outcomes` file.

The test passes when the explored set is a subset of the declared set and, when the exploration completed, equal to it.

The litmus programs L1–L4 (§4.4.6) are the first such tests.

---

## O-7 Debug information

### O-7.1 Format

Both backends emit DWARF 5 with `DW_AT_language = DW_LANG_Algol68` (0x44) and, where the consumer supports DWARF 6
names, `DW_LNAME_Algol68` (0x2e).

#### The C backend

The C backend reaches this through `#line` directives naming the PA/68 source, and by passing the language code to the C
compiler where it allows it.

Otherwise the generated C carries the PA/68 positions, and the section `pa68_record` (O-4.2) marks the object as one of
PA/68.

#### When it is written

The compiler writes the entities of O-7.2 and the `#line` directives on request (`-g`). The request changes neither the
code nor the data of a program.

#### What a debugger is told

A debugger shows the right value of an identifier or says that it has none. An identifier that is seen at a place and
has no value to show there is known there all the same.

Between two instructions that store one value, the value may be part old and part new.

### O-7.2 Mapping of constructs

| PA/68 construct | DWARF entity |
|---|---|
| identifier ascribed a name (variable declaration) | `DW_TAG_variable` whose type is the referent mode; the name itself is the location |
| identifier ascribed a value (identity declaration) | `DW_TAG_variable` whose type is constant (`DW_TAG_const_type`) where the mode is plain |
| identifier of a routine around or of a module | `DW_TAG_variable` in each routine that applies it, whose place leads through the environs |
| identifier that a parallel or concurrent body takes from outside | `DW_TAG_variable` in the body: the value that the body holds |
| routine (procedure or operator) | `DW_TAG_subprogram`, operators named by their canonical spelling; the base of its frame is its environ. No static link is given: a debugger that finds no frame for it takes another activation of the routine around |
| plain modes | base types with the manifest widths |
| `REF M` | `DW_TAG_pointer_type` to `M` |
| rows | `DW_TAG_array_type` over the descriptor: the place of the data and the bounds are expressions that read it, so that a debugger without Algol 68 support shows the elements; where they do not lie side by side, no place |
| rows inside the elements of a row | `DW_TAG_structure_type` for the descriptor (elements, offset, bounds, strides) |
| `STRUCT` | `DW_TAG_structure_type` with members in field order |
| `UNION` | `DW_TAG_variant_part` discriminated by the constituent tag; inside the elements of a row the constituent alone |
| `PROC` and `PURE PROC` values | structure of code pointer and environ pointer, under the name of the mode |
| `FUT M` | `DW_TAG_pointer_type` to the record of the task: its state, and the place of its value when it has yielded |
| environs and ranges | `DW_TAG_lexical_block` nesting following the Report's ranges |
| logical tasks | per-task stacks are ordinary threads or fibers; the task path is exposed through the runtime's `pa68 task path` symbol for debugger scripts |

Mode names in debug information are the canonical spellings of the dumps (O-5.3).

The mapping is that of native programs. The variables of a program compiled through C and of a session are not in
release 1.0.

### O-7.3 Debugger support

gdb 17 has no Algol 68 language mode (it reports the language code as unknown), but reads the line tables and types.

#### The package for gdb

The repository shall provide `tools/pa68-gdb.py`, a gdb Python package that pretty-prints

- rows through their descriptors, and strings as text;
- unions by their current constituent;
- environs by their visible identifiers;
- the logical task path of the selected thread or fiber.

It offers the commands `pa68 tasks`, `pa68 task path` and `pa68 futures`.

Expressions are typed in C syntax until a language mode exists: ALGOL 68 expressions in gdb are not in release 1.0. The
package documents the mapping of O-7.2 for that purpose.

---

## O-8 Tracing and performance diagnostics

### O-8.1 Parallelization explanations

`pa68 --explain-parallelization` lists, for every construct the optimiser considered under §6.5 and §4.4.4, one line

```text
file:line:column: construct: decision (rule) reason
```

| Part | What it is |
|---|---|
| `decision` | `transformed` or `retained` |
| `rule` | the Foundation clause that licensed or forbade the transformation, for example `§6.5 independence`, `§4.4.4 escape`, `§5.12.3 association` |
| `reason` | the effect or dependency that blocked it |

The output is deterministic and is itself a dump (O-5.1).

### O-8.2 Event trace

`PA68_TRACE` records one event per line:

```text
t=<logical time> worker=<w> task=<path> event=<kind> pos=<file:line:column> [detail]
```

`kind` is one of `start`, `suspend`, `resume`, `complete`, `fail`, `cancel`, `await`, `up`, `down`, `steal`, `publish`.

#### Time

Logical time is a per-run counter, never wall-clock time, so that traces of equal schedules are identical and replayable
(O-6.1).

Wall-clock measurements, when requested with `PA68_TRACE_TIMING=1`, are appended as a separate field that replay
ignores.

---

## O-9 Conformance tests implied by this document

### Diagnostics and failures

1. Every diagnostic code of O-2.4 has a positive and a negative test. The text and JSON forms of the same diagnostic
   agree field by field.
2. Position counting: tags with blanks and newlines, tabs, multi-byte characters, comments spanning lines. The reported
   position is the token start.
3. Failure reports: one program per failure class, checked for code, origin position, task path and propagation trace;
   equivalence under every worker count and seed (§10.9).
4. Exit statuses of O-3.4 for success, program failure, usage error, rejected unit, internal error, resource exhaustion
   and deadlock.

### Checks and dumps

5. Check sets: each check enabled alone and disabled alone; artifacts record the set; `--pa68-record` prints it;
   mixed-record linking is diagnosed as specified.
6. `assert`: failing and passing contracts, elision with the check disabled including the non-elaboration of the
   argument, hiding by an inner declaration.
7. Dumps: two runs are byte identical; the token dump of the corpora equals the golden files; the fixpoint of O-5.4 on
   the toolchain sources.

### Scheduling, debugging, parallelization

8. Scheduler controls: results of category-1 and category-3 programs are identical over the matrix of workers, seeds and
   suspension probabilities; recording and replay reproduce a schedule; a divergent replay is diagnosed.
9. Exploration: the litmus programs of §4.4.6 yield exactly their documented outcome sets; the bound is reported as
   incomplete when exceeded.
10. Debug information: the language code, one entity per row of O-7.2, and the gdb package's pretty-printers on a
    program containing every mode constructor.
11. `--explain-parallelization` output is deterministic and names a Foundation rule for every decision.

---

## O-10 Implementation status

### What is provided

| Item | What there is |
|---|---|
| O-2.1, O-2.3 | the diagnostic text format and positions |
| O-2.2, O-3.4 | the severities, and the exit statuses 0 to 3 and 70 to 72 |
| O-2.4 | every family but `E-SCOPE`, of which no code is given; of `E-RT` the code `E-RT-2`; the failure classes of O-3.1 but `isolation` |
| O-3.1 to O-3.3 | the failure outcome report with the logical task path and the `AWAIT` propagation notes |
| O-4.1 | the check set but `isolation`; `undefined` where the representation shows it; the names `bounds`, `overflow` and `real` by the option and by the pragmat |
| O-4.2 | the record in every object, interface and program, `--pa68-record`, and `E-MOD-23`; beside it, in the section `.pa68` of an object and a program, the libraries and the C functions taken for pure |
| O-4.3 | `assert`; its check has no name and is always made |
| O-5.1 to O-5.3 | a dump a stage, each by a tool of its own: `pa68lex`, `pa68skel`, `pa68parse`, `pa68modes`, `pa68ident`, `pa68coerce`, `pa68scope`, `pa68effects`, `pa68ir`; the C text by `pa68c` |
| O-5.4 | the stage ladder fixpoint, of the native text too: `make check-fixpoint`, `make check-fixpoint-c`, for every driver of the toolchain |
| O-6.1 | `PA68_WORKERS` |
| O-7.1 | in the native text a line table and call frame information; with `-g` the language code there, and `#line` directives in the C text |
| O-7.2 | with `-g`, in the native text: routines, parameters, variables, identities and ranges, what a routine applies of those around it and what a body takes from outside; the modes |
| O-7.3 | the package for gdb with its printers and commands, for native programs |

### What is not provided

`spec/conformance.md` says of each where a program meets it, and which of them release 1.0 is to have (sections 7 and
10).

| Item | What is missing |
|---|---|
| O-2.2, O-2.5 | `-Werror` and `--diagnostics=json`: unknown switches |
| O-3.5 | the listing of abandoned failures; `PA68_DIAGNOSTICS` is not read |
| O-4.1 | the check `isolation` |
| O-5.3 | in the `coerced` dump the strengths and the balancing productions; in the `ir` dump the sharing classification and the effect class |
| O-6 | every variable but `PA68_WORKERS`: none of them is read; `--explore` |
| O-7.1 | the language code through C |
| O-7.2 | `FORMAT`, `FILE` and `CHANNEL` values, which have a name and a size only; the symbol `pa68 task path`: the command of the package has its name |
| O-7.2, O-7.3 | the variables of a program compiled through C and of a session; ALGOL 68 expressions in gdb |
| O-8 | `--explain-parallelization`, and traces |
