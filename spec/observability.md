# Observability, diagnostics and debugging — PA/68 Foundation companion

**Status:** Draft 0.1 (2026-11-04), companion to the Foundation Specification Release 1.3.
Section references of the form §n.n are to the Foundation Specification; references of the
form O-n.n are to this document.

### Reading conventions

Normative terms as in §0.8. Diagnostic codes are normative where this document or the
Foundation says so; message wording is never normative. Code examples use UPPER stropping.

---

## O-1 Purpose and scope

The project premises require the debugging facilities to be formalised early, so that they
enter the Foundation instead of growing per engine. This document fixes the **observable
surface** of the PA/68 toolchain: how diagnostics, failure outcomes, dumps, scheduler
controls, debug information and traces look, and what every engine must agree on.

Every execution engine of §7 (the reference interpreter, the ahead-of-time backends, the JIT)
and every stage of the bootstrap shall produce the observable surface defined here, bit for
bit where this document says *identical*, so that differential validation (§10.7) can compare
engines by their observable surface alone.

Nothing in this document changes the meaning of a Report-profile program (§0.3). Everything
observable here is either outside the program (the compiler's output, environment variables,
debug information) or is the documented policy of an undefined situation (§0.7).

---

## O-2 Diagnostics

### O-2.1 Text format

A diagnostic is one line of the form

```text
file:line:column: severity CODE: message
```

* `file` is the path as given to the toolchain; `line` and `column` are the position of the
  construct (O-2.3).
* `severity` is `error`, `warning` or `note`. A `note` always follows an `error` or `warning`
  and elaborates it; it has no code of its own.
* `CODE` is a stable diagnostic code (O-2.4). It is present on every error and warning.
* `message` is free text in one line, without a terminating full stop.

The reference form is what `pa68lex` emits today; all other tools shall emit the same shape.
Additional lines of context (source excerpt, caret) may follow a diagnostic when the output is
a terminal, and shall not be emitted when `--diagnostics=json` is selected (O-2.5).

A diagnostic emitted at run time (a failure outcome, O-3) appends the logical task path
after the message, separated by ` in task `.

### O-2.2 Severities and exit status

| Severity | Meaning | Effect on the toolchain |
|---|---|---|
| `error` | the unit is rejected or the program has failed | no artifact is produced; exit status per O-3.4 |
| `warning` | accepted, but the construct is suspicious or implementation-dependent | artifact produced; `-Werror` promotes to `error` |
| `note` | additional information attached to the preceding diagnostic | none |

A warning shall never be the only way a conformance requirement is communicated: anything the
Foundation says *shall be rejected* is an `error`.

### O-2.3 Positions

Positions are 1-based `line:column`. A line ends at LF (code point 10); CR (13) is a blank.
The column counts **characters** (Unicode scalar values after the source decoding of the
manifest), not bytes; a tab counts as one character. The position of a construct is the
position of its first token, which is the position the lexer records as the token start; the
position of a token that spans lines (a tag containing a newline, a comment) is its start.

Every stage shall carry the source attribution of §7.1 so that any diagnostic, dump entry or
failure can name the originating token. Generated or synthesised constructs (coercions
inserted by §2.7, loop expansions of the bootstrap neutralizer) carry the position of the
construct that caused them.

### O-2.4 Code families

Codes have the form `E-FAMILY-n`. A code that a document of the specification gives has a
number below 100 in its family, a new one of the implementation a number from 100 on (D131). The implementation's codes
given before that keep their numbers, also those below 100. A code keeps its meaning, its class and its number. The
families and their authority:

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
| `E-RT-n` | runtime diagnostics that are not failure outcomes (resource warnings, abandoned failures) | this document |
| `W-name` | warnings | this document (`W-scope`, `W-conformity`, `W-separator`), Companion M (`W-stack`, `W-before`), the document on `VEC` (`W-vec`), the manifest (`W-pragmat`); any other is an implementation code |
| `F-name` | failure outcomes, by their class (O-3) | Foundation §8.8 |

Warnings carry a word in place of a number. `W-scope`: a scope condition of the Report that is
checked statically and may be violated at run time. `W-conformity`: a conformity clause without an
`OUT` part names no alternative for a constituent of its union; for such a value the clause yields
`SKIP` (RR 3.4.2), an undefined value where one is expected and nothing in a void position.
`OUT SKIP` states that the omission is meant. `W-separator`: a semicolon stands before the closing symbol of a
clause, with no unit behind it (RR 3.2.1.b); it is taken as if it were not there.

Rules: a code, once published in a release, is never reused for a different condition; a code
may be retired. Numbers below 100 in a Foundation-governed family are reserved for the
Foundation. The traceability matrix (§10.2) lists every code with its positive and negative
tests.

### O-2.5 Machine-readable form

With `--diagnostics=json` each diagnostic is one JSON object per line:

```json
{"file":"x.a68","line":12,"column":7,"severity":"error","code":"E-MODE-5","message":"...",
 "task":"main/DPAR@x.a68:30:5[2]","notes":[{"file":"x.a68","line":9,"column":3,"message":"..."}]}
```

Keys are fixed and in this order; `task` and `notes` are omitted when empty. The same form is
produced by the runtime for failure outcomes when the environment variable `PA68_DIAGNOSTICS`
is `json`.

---

## O-3 Failure outcome reports

### O-3.1 Layout

A failure outcome (§5.11.1) that becomes a program failure (§8.8) is reported on the
standard error file as one diagnostic followed by notes:

```text
prog.a68:41:12: error F-bounds: index 11 outside bounds [1 : 10] in task main/DPAR FOR@prog.a68:38:5[11]
prog.a68:55:7: note: propagated through AWAIT
prog.a68:60:3: note: propagated through AWAIT
```

* The code of a failure outcome is `F-` followed by the failure class of the manifest (§0.7):
  `bounds`, `scope`, `integral overflow` (written `F-integral-overflow`), `real exception`,
  `division by zero`, `nil dereference`, `undefined value`, `loop step`, `deadlock`,
  `resource exhaustion`, `isolation` (§5.14), `assertion` (O-4.3), `implementation`.
  Blanks in a class name become hyphens in the code.
* The position is the **origin position**; the task is the **origin task path** (O-3.2).
* Each `AWAIT` of the **propagation trace** (§5.11.3) is one `note` in propagation order; an `AWAIT` that the
  outcome passes again in a row (a recursion through futures) is one note with the count, `(N times)` (X203b).
* The message is the implementation message; it is informative (§5.11.1).

Two reports describe equivalent failure outcomes iff code, origin position and origin task
path coincide (§5.11.1); determinism tests (§10.9) compare exactly these three fields.

### O-3.2 Logical task path

The logical task path (§8.8) is written as a path from the user task to the failing task:

```text
main[/construct@file:line:column[index]]...
```

`construct` is `PAR`, `DPAR`, `DPAR FOR` or `ASYNC`; `index` is the constituent number
(source order) for `PAR` and `DPAR`, the iteration ordinal for `DPAR FOR`, and is absent for
`ASYNC` (the creation position identifies it). The path is the only task identity ever shown:
worker numbers, thread identifiers and addresses are never part of a report. A path longer than 2000 characters is
written as its first 2000 characters followed by `...` (X203b), on every engine; what is compared is the written
form.

### O-3.3 Program failure behaviour

On a program failure the runtime shall (§8.8, §4.3): stop starting tasks, terminate all logical
tasks at their next cancellation point, complete pending output on the standard files so that
already written output is not lost, emit the report of O-3.1, then terminate with the exit
status of O-3.4. Output written after the failing action by other tasks before they reach a
cancellation point may or may not appear; tests shall not depend on it.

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
| other | chosen by the program through `posix exit` / the system prelude |

Rationale: 0–3 are the statuses scripts test for and match common compiler practice; 70–72
follow the BSD `sysexits.h` range (64–78), which is reserved by convention and therefore
unlikely to collide with statuses a program chooses itself; `deadlock` and `resource
exhaustion` are separated because the scheduler matrix (§10.5) classifies them differently
(categories 4 and 5 of §10.4) and must distinguish them without parsing messages.

### O-3.5 Abandoned failures at shutdown

At program termination (§8.9) failures retained by futures that were never awaited are
discarded and are not program failures. When `PA68_DIAGNOSTICS` is `verbose`, each is listed
once on standard error as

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

PA/68 switches `bounds`, `overflow` and `real` (the real exceptions under the `trap` policy);
the other checks of the set are made always and are no names of `--check` (decision D78,
2026-11-22: a tool refuses them as any name it does not know).

Checks are selected per compilation unit by the pragmat `PR check bounds, no-overflow PR`
or the option `--check=…` (a comma-separated list of names, `no-` prefixed names, `all`
and `none`; the pragmat, wherever it stands in a compilation's texts, is read after the option
and holds for the whole compilation). Defaults: the reference implementation
enables everything; the compilers enable everything but `overflow`, since integral overflow
is a defined wrap-around in PA/68 (manifest §7, decision D27) and the check exists for
debugging. `bounds` covers subscripts, trims and the bounds comparison of a row assignation
(decision D28). Disabling a check never makes a Report-undefined situation defined: the program
remains category 4 (§10.4).

### O-4.2 Recording in artifacts

Every artifact shall record, in a form the toolchain can read back: the manifest version
(§0.2), the profile (§0.3), the memory-model mode (§4.4.5), the active check set, the
dynamic-isolation selection (§5.14), and the engine and optimisation level that produced it.
Object files and interfaces carry the record in a named section (`.pa68.record`, analogous to
the module exports section); executables answer `--pa68-record` on the command line by
printing it. Linking units whose records disagree on manifest version or memory-model mode is
an error `E-MOD-10`; disagreement on check sets is permitted and reported by `--pa68-record`.

### O-4.3 Assertions

The Report has no assertion construct. PA/68 provides the library-prelude procedure

```algol68
PROC assert = (BOOL condition) VOID: ...
```

available in both profiles through the library prelude of §4.9, which is the Foundation's hook
for facilities outside the Report. A false condition is a failure of class `assertion` at the
call position. When the `assert` check is disabled, calls that the compiler identifies as the
library-prelude `assert` are not elaborated at all, including their argument; this is the
documented semantics of the check level and is recorded in the artifact (O-4.2).

Rationale for a procedure rather than a bold word: the Report profile may not reserve
additional bold words (§0.3), and a procedure identifier can be hidden by an inner
declaration exactly as any library identifier can, so no Report-profile program changes
meaning. The bootstrap base supplies the same procedure for ga68. A bold `ASSERT` unit is
not introduced; should one be wanted for the extended profile it goes through Appendix B.

---

## O-5 Canonical dumps

### O-5.1 Principle

`pa68 --dump=STAGE` writes the result of a stage as deterministic, diffable text:
stable ordering (source order, then declaration order), indices instead of addresses, no
timestamps, no absolute paths (the file name as given), no worker or thread identifiers.
Two runs of any engine on the same input with the same options produce identical dumps.
Stages: `tokens`, `skeleton` (bracket structure and indicants per range), `ast`, `modes`,
`coerced` (annotated tree with inserted coercions and balancing derivations), `ir`, and for
the C backend `c`.

### O-5.2 The token dump

The token dump is the format of `pa68lex` (`src/driver/pa68lex.a68`): one line per token,
including the final `eof` token,

```text
line:column kind |slice| =symbol
```

* `kind` is the token class name: `eof`, `tag`, `boldtag`, `int`, `real`, `bits`, `char`,
  `string`, `operator`, `pragmat`, `bad`; the special symbols as themselves (`(`, `)`, `[`,
  `]`, `,`, `;`, `:`, `:=`, `=`, `:=:`, `:/=:`, `@`, `|`, `|:`); format items `$open`,
  `$close`, `$letter`, `$digits`, `$string`, `$sign`, `$point`, `$comma`, `$(`, `$)`,
  `$unit(`, `$unit)`; and every reserved bold word by its upper-case spelling.
* `|slice|` is the source text of the token verbatim; it is omitted for a token of length 0
  (`eof`).
* `=symbol` is the interned canonical spelling (tags without blanks and underscores, bold
  words in upper case, denotations without blanks, decoded string contents, pragmat text
  trimmed); it is omitted when the token has no symbol.

`pa68lex --count` prints instead `file: N tokens, S symbols, D diagnostics` with `N`
excluding `eof`. Diagnostics go to standard error in the form of O-2.1.

### O-5.3 Later dumps

Later dumps shall reference nodes by table index, modes by their canonical spelling (§2.3) or
table index, and positions by `line:column`. The `coerced` dump shows every inserted coercion
with its strength and the balancing production that justified it (§2.6–2.7), so that
coercion tests can be written against the dump. The `ir` dump shows one instruction per line
with its sharing classification (§4.4.4) and effect class (§6.1).

### O-5.4 The stage ladder fixpoint

The bootstrap fixpoint of `doc/bootstrap.md` is **defined** as: for every source of the
toolchain, the `ir` dump produced by stage 1 equals the `ir` dump produced by stage 2, and the
generated C of stage 1 equals that of stage 2. Equality is byte equality of the dumps.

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

None of these variables may change the result of a category-1 or category-3 program (§0.5,
§10.4); the determinism tests of §10.9 run the full matrix over them.

### O-6.2 Exhaustive interleaving exploration

The reference engine offers `pa68 run --explore[=bound] prog.a68`, which enumerates the
interleavings of the inseparable actions I1–I6 (§4.4.2) of all logical tasks of a Report
program under SC-IA (§4.4.3), and reports the **set of distinct observable outcomes**: standard
output, exit status and, for failures, code and origin per O-3.1.

* Only actions on potentially shared locations and synchronization actions are scheduling
  points; task-private actions are executed atomically between them (partial-order reduction
  is permitted but shall not change the outcome set).
* `bound` limits the number of explored schedules; exceeding it, or exceeding the time limit,
  reports the set as incomplete. The default bound is recorded in the manifest.
* Output form: one line per distinct outcome, `outcome k: status s, output <quoted>`, followed
  by one witness schedule in the `PA68_TRACE` format (O-8.2) that can be replayed.

A category-2 test (§10.4) declares its permitted outcome set in a sibling `.outcomes` file;
the test passes when the explored set is a subset of the declared set and, when the
exploration completed, equal to it. The litmus programs L1–L4 (§4.4.6) are the first such
tests.

---

## O-7 Debug information

### O-7.1 Format

Both backends emit DWARF 5 with `DW_AT_language = DW_LANG_Algol68` (0x44) and, where the
consumer supports DWARF 6 names, `DW_LNAME_Algol68` (0x2e). The C backend reaches this through
`#line` directives naming the PA/68 source and by passing the language code to the C compiler
where it allows it; otherwise the generated C carries the PA/68 positions and the language is
recorded in `.pa68.record` (O-4.2).

### O-7.2 Mapping of constructs

| PA/68 construct | DWARF entity |
|---|---|
| identifier ascribed a name (variable declaration) | `DW_TAG_variable` whose type is the referent mode; the name itself is the location |
| identifier ascribed a value (identity declaration) | `DW_TAG_variable` marked constant (`DW_AT_const_value` where known) |
| routine (procedure or operator) | `DW_TAG_subprogram`, operators named by their canonical spelling, with the environ as a static link (`DW_AT_static_link`) |
| plain modes | base types with the manifest widths |
| `REF M` | `DW_TAG_pointer_type` to `M` |
| rows | `DW_TAG_structure_type` for the descriptor (bounds, strides, element pointer) with `DW_TAG_array_type` for the element storage, so that a debugger without Algol 68 support can still walk them |
| `STRUCT` | `DW_TAG_structure_type` with members in field order |
| `UNION` | `DW_TAG_variant_part` discriminated by the constituent tag |
| `PROC` values | structure of code pointer and environ pointer |
| `FUT M`, `PURE PROC` | as their runtime records, with a `DW_AT_description` naming the qualifier |
| environs and ranges | `DW_TAG_lexical_block` nesting following the Report's ranges |
| logical tasks | per-task stacks are ordinary threads or fibers; the task path is exposed through the runtime's `pa68 task path` symbol for debugger scripts |

Mode names in debug information are the canonical spellings of the dumps (O-5.3).

### O-7.3 Debugger support

gdb 17 has no Algol 68 language mode (it reports the language code as unknown) but reads the
line tables and types. The repository shall provide `tools/pa68-gdb.py`, a gdb Python
package that pretty-prints rows through their descriptors, strings as text, unions by their
current constituent, environs by their visible identifiers, and the logical task path of the
selected thread or fiber, and that offers `pa68 tasks`, `pa68 task path` and `pa68 futures`
commands. Expressions are typed in C syntax until a language mode exists; the package
documents the mapping of O-7.2 for that purpose.

---

## O-8 Tracing and performance diagnostics

### O-8.1 Parallelization explanations

`pa68 --explain-parallelization` lists, for every construct the optimiser considered under
§6.5 and §4.4.4, one line

```text
file:line:column: construct: decision (rule) reason
```

where `decision` is `transformed` or `retained`, `rule` names the Foundation clause that
licensed or forbade the transformation (for example `§6.5 independence`, `§4.4.4 escape`,
`§5.12.3 association`), and `reason` names the effect or dependency that blocked it. The
output is deterministic and is itself a dump (O-5.1).

### O-8.2 Event trace

`PA68_TRACE` records one event per line:

```text
t=<logical time> worker=<w> task=<path> event=<kind> pos=<file:line:column> [detail]
```

with `kind` one of `start`, `suspend`, `resume`, `complete`, `fail`, `cancel`, `await`,
`up`, `down`, `steal`, `publish`. Logical time is a per-run counter, never wall-clock time,
so that traces of equal schedules are identical and replayable (O-6.1). Wall-clock
measurements, when requested with `PA68_TRACE_TIMING=1`, are appended as a separate field that
replay ignores.

---

## O-9 Conformance tests implied by this document

1. Every diagnostic code of O-2.4 has a positive and a negative test; the text and JSON
   forms of the same diagnostic agree field by field.
2. Position counting: tags with blanks and newlines, tabs, multi-byte characters, comments
   spanning lines; the reported position is the token start.
3. Failure reports: one program per failure class, checked for code, origin position, task
   path and propagation trace; equivalence under every worker count and seed (§10.9).
4. Exit statuses of O-3.4 for success, program failure, usage error, rejected unit, internal
   error, resource exhaustion and deadlock.
5. Check sets: each check enabled alone and disabled alone; artifacts record the set;
   `--pa68-record` prints it; mixed-record linking is diagnosed as specified.
6. `assert`: failing and passing contracts, elision with the check disabled including the
   non-elaboration of the argument, hiding by an inner declaration.
7. Dumps: two runs are byte identical; the token dump of the corpora equals the golden files;
   the fixpoint of O-5.4 on the toolchain sources.
8. Scheduler controls: results of category-1 and category-3 programs are identical over the
   matrix of workers, seeds and suspension probabilities; recording and replay reproduce a
   schedule; a divergent replay is diagnosed.
9. Exploration: the litmus programs of §4.4.6 yield exactly their documented outcome sets;
   the bound is reported as incomplete when exceeded.
10. Debug information: the language code, one entity per row of O-7.2, and the gdb package's
    pretty-printers on a program containing every mode constructor.
11. `--explain-parallelization` output is deterministic and names a Foundation rule for every
    decision.

---

## O-10 Implementation status (stage 1, 2026-11-06)

Implemented in both engines: the diagnostic text format and positions (O-2.1, O-2.3), the
severities and exit statuses 0–3 and 70–72 (O-2.2, O-3.4), the code families `E-SYN`, `E-LEX`,
`E-ID`, `E-MODE`, `E-CAP`, `E-EFF`, `E-PURE`, `E-IR`, `W-scope`, `W-conformity` and the failure classes of the
manifest §7 (O-2.4), the failure outcome report with the logical task path and the `AWAIT`
propagation notes (O-3.1–O-3.3), the check set with every check enabled (O-4.1: `bounds`,
`nil`, `scope`, `overflow` for integers, `assert`; `undefined` where the representation shows
it; `isolation` is not applicable yet), the canonical dumps of every stage (`pa68lex`,
`pa68skel`, `pa68parse`, `pa68modes`, `pa68ident`, `pa68coerce`, `pa68scope`, `pa68effects`,
`pa68ir`; O-5.1–O-5.3) and the stage ladder fixpoint of O-5.4 (`make check-fixpoint`: for every
driver of the toolchain the C text and the `ir` dump of stage 1 equal those of stage 2). Not
implemented yet: the machine-readable form (O-2.5), check selection by pragmat or option and
the artifact record (O-4.2, O-4.3 contract syntax beyond `assert`), abandoned-failure listing
(O-3.5), scheduler controls, recording and exploration (O-6: stage 1 runs one logical task;
deterministic bodies are elaborated inline), debug information beyond C `-g` through the C
backend (O-7), and tracing (O-8).
