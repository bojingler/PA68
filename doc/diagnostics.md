# The diagnostics: every code the tools say

Every code that a tool of PA/68 writes, what it means, which pass or engine writes it, and a test of the repository
that shows it. A refusal or a warning of the compiler is one line on the standard error,

    FILE:LINE:COLUMN: error CODE: MESSAGE
    FILE:LINE:COLUMN: warning CODE: MESSAGE

and a program that fails at run time writes one line in the same form, with the failure's code and the path of the
task behind the message (`... in task main`), then a note for every `AWAIT` its failure passed through
(`FILE:LINE:COLUMN: note: propagated through AWAIT`), and ends with the status of the failure (spec/observability.md
O-2, O-3). A position is a line and a column counted in characters. The message is for the reader; the code is what
a script tests.

The tables are held to the sources by `make check-codes` (`tests/tools/codes-check.py`): every code that a source of
the compiler, the runtimes or the prelude can write is a row here; every row is written by a source or is marked as
never issued or retired, and then no source writes it; the passes a row names are the ones whose sources write the
code; the test a row names shows the code in its golden (or in the line of the Makefile that checks it), a row
that says `unreachable` is a guard of a source that no program reaches (its meaning says why, and no golden may hold
it; X157), and a row that names none names no code a golden shows; every code in a golden of the tests (`tests/**/*.diag`, the
transcripts `tests/repl/*.out`) and every code a document of the repository or a check tool names is a row; and the
statuses of the failures are those of the runtimes and of `doc/options.md`. A new code is a row of this file and a line of the frozen list (below) in the change that makes it.

What a tool says about its command line (an unknown switch, a file that cannot be opened, a text that cannot be
written) has no code: `doc/options.md` has those lines and their status 2.

## What a code promises

The meaning, the class and the number of a code stay. A script that tests codes keeps working with later versions.

- **Meaning**: a code is told for the condition its title names, the words in bold in the tables, and for no other.
- **Class**: a refusal (`E-`), a warning (`W-`) or a failure (`F-`) stays one, and a failure keeps its status.
- **Number**: it is never given again. A code that is told no more stays in the tables, marked `retired`.

A refusal may be lifted. The program is then accepted, and the code is told in fewer programs or retired. `doc/differences.md` says what is refused
only because PA/68 does not have it, and what to write instead.

### What may change

- the wording of a message, and what the tables say behind a title;
- which of several codes a broken text draws, how many of them, and in which order;
- the position of a refusal or a warning;
- new codes.

### Numbers

The specification numbers its codes below 100 in every family, the implementation from 100 on. Some codes of the
implementation have a number below 100: they were given before this rule.

A code marked `never issued` has its meaning from the specification. Nothing tells it.

### The frozen list

`tests/codes.frozen` has a line for every code: its state, its status and its title. `make check-codes` compares it with
the tables of this file and refuses a code that is removed, renumbered, given to another condition or to another class.

The list grows by blocks, each with the name of the version that makes its codes. A new code goes into the last one.

The head of the list, which says what is promised, and every block that is closed are held by a
digest in `tests/tools/codes-check.py`; a release closes its own.

## The statuses

- The compiler (`pa68c`), the engines (`pa68run`, `pa68i`, `pa68nrun`, `pa68crun`, `pa68jrun`) and the wrappers
  (`pa68nc`, `pa68cc`) end with 3 where any `E-` code was said, and with nothing of the program run or written.
- The tools that dump a pass (`pa68ir` to `pa68skel`, `pa68lex`) and the neutralizer end with 3 where they refuse the
  text (spec/observability.md O-3.4; until X157 with 1); `pa68restyle` reads no further than its lexer needs and says
  nothing of the language (its `--check` ends with 1 for a text that is not in the house style).
- A fault of the IR verifier (`E-IR-1`) ends the tool with 70 where nothing else was found, as a fault of the toolchain
  does (until X157 with 3); `pa68lex` ends with 70 where its own round trip fails.
- A warning (`W-`) never changes a status, and the tools go on: a program with warnings is compiled and runs.
- A failure (`F-`) ends the program with the status of its class: 70 `F-implementation`, 71
  `F-resource-exhaustion`, 72 `F-deadlock`, 1 every other (the table below). A failure that is not the program's
  own (the runtime's memory refused before a position is known, a stack exhausted) is written `pa68: error F-...`,
  without a position.

## The passes

The column "Said by" names the pass whose source writes a code. The front end runs every pass behind an error, so a
broken text may draw codes of several passes; those behind the first are often consequences of it.

| Pass | Source | What it reads | Its dump |
|---|---|---|---|
| lexer | `src/lex/lexer.a68` | characters into symbols (spec/manifest.md section 4) | `pa68lex` |
| skeleton | `src/syntax/skeleton.a68` | the brackets, and what each range declares as a bold word | `pa68skel` |
| parser | `src/syntax/parser.a68` | the syntax tree, the syntax of format texts | `pa68parse` |
| link | `src/syntax/compilation.a68` | the units of a compilation: the standard environment, the modules given and found, their revelations | `pa68ident` |
| identification | `src/sema/ident.a68` | every applied identifier, label, operator and module to its declaration (RR 7.2) | `pa68ident` |
| modes | `src/sema/modes.a68` | the declarers into modes: well formed, unions, bounds (RR 4.6, 7.4) | `pa68modes` |
| coercion | `src/sema/coerce.a68` | the modes of the units and their coercions (RR 6), operators, denotations, holes | `pa68coerce` |
| scope | `src/sema/scope.a68` | the scope conditions that can be decided before the run (RR 2.1.3.6, 5.2.1.2.b) | `pa68scope` |
| effects | `src/sema/effects.a68` | the deterministic bodies, pure routine texts, captures, invocations of modules (Foundation §5, §6) | `pa68effects` |
| lowering | `src/ir/lower.a68` | the intermediate representation; its codes are refusals of what is not built, or faults of the compiler | `pa68ir` |
| verifier | `src/ir/ir.a68` | the intermediate representation checked before any engine runs it | `pa68ir` |
| interfaces | `src/backend/interfaces.a68` | the interface of a packet compiled for linking: the declarations other compilations read of it (M3, spec/modules.md section 10) | `pa68c --module` |
| neutralizer | `src/boot/neutralize.a68` | the bootstrap dialect of the compiler's own sources (`doc/bootstrap.md`) | `pa68neutralize` |

## Lexical (`E-LEX`)

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-LEX-1` | **an indication spelled like a reserved word of the extensions, imported from a Report-profile unit**. Retired: no unit of the Report profile exports, a module being extended-profile text in every compilation that reads it (Foundation §0.3, §1.7); a module that declares such a word is refused with `E-SYN-53` | retired | — |
| `E-LEX-100` | **a character that begins no symbol, or a malformed UTF-8 sequence**: a character that is not worthy outside comments and denotations (spec/manifest.md 4.1; the message gives its code point), or a point that begins no denotation; wherever it stands (a comment, a pragmat, a string, a format text, the prose of a Markdown source), a malformed UTF-8 sequence or the replacement character U+FFFD that is read for one, once for a run (spec/manifest.md 3.3, D122; X219) | lexer | `tests/lex/lexerrors.a68` |
| `E-LEX-101` | **a string denotation that is not closed on its line** | lexer | `tests/lex/lexerrors.a68` |
| `E-LEX-102` | **a comment that is not closed**: `#`, `CO`, `COMMENT`, `{`, and `NOTE` with `--gnu` | lexer | `tests/lex/lexerrors.a68` |
| `E-LEX-103` | **a pragmat that is not closed** (`PR`, `PRAGMAT`) | lexer | `tests/run/fail_pragmat_open.a68` |
| `E-LEX-104` | **a bits denotation whose radix is not 2, 4, 8 or 16, or that has no digits** | lexer | `tests/lex/lexerrors.a68` |
| `E-LEX-105` | **a string break that is malformed, unknown, or denotes no character** (spec/manifest.md 3.4): an apostrophe inside a string is a break | lexer | `tests/lex/lexerrors.a68` |
| `E-LEX-106` | **a format text that is not closed** | lexer | `tests/run/fail_format_open.a68` |
| `E-LEX-107` | **a character that has no place in a format text** | lexer | `tests/syntax/format_bad.a68` |

## Syntax (`E-SYN`)

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-SYN-1` | **brackets nested deeper than the documented limit**: 1024 levels (spec/manifest.md section 10) | skeleton | `tests/run/fail_nesting.a68` |
| `E-SYN-2` | **a closing bracket without its opener** | skeleton | `tests/run/fail_closer.a68` |
| `E-SYN-3` | **a closing bracket that does not match its opener**; the message names both | skeleton | `tests/modes/unnamed.a68` |
| `E-SYN-4` | **a bracket that is not closed at the end of the text** | skeleton | `tests/run/fail_loop_unfinished.a68` |
| `E-SYN-10` | **one symbol was expected and another found**; the message names both (`:=` where a mode, a priority or an operation is defined by `=` gives the reason, and is passed over: X186) | parser | `tests/run/fail_loop_headless.a68` |
| `E-SYN-11` | **`PURE` before a declarer that is no `PROC`** | parser | `tests/run/fail_mode_reserved.a68` |
| `E-SYN-12` | **a declarer is expected** | parser | `tests/syntax/declarer_expected.a68` |
| `E-SYN-13` | **a field selector is expected in a structure declarer** | parser | `tests/run/fail_union_broken.a68` |
| `E-SYN-14` | **a mode indication is expected** behind `MODE`, or behind the comma of its list (whatever stands there and is followed by `=` is passed over as an identifier is; where nothing of a definition follows, the declaration ends: X188) | parser | `tests/run/fail_mode_reserved.a68` |
| `E-SYN-15` | **an operator is expected behind `OP` or `PRIO`** (where nothing of a definition follows, the declaration ends, and an operation without its operator is not added: X188) | parser | `tests/run/fail_operator_expected.a68` |
| `E-SYN-16` | **a priority without a number** (`PRIO PLUS = ;`) | parser | `tests/run/fail_priority_digit.a68` |
| `E-SYN-17` | **an identifier is expected behind `PROC`**. A guard: the parser reads `PROC` as the head of such a declaration only where an identifier follows, and behind its comma only where another one does | parser | unreachable |
| `E-SYN-18` | **an identifier is expected behind the declarer of a declaration** (`PUB INT = 1`) | parser | `tests/run/fail_declaration_identifier.a68` |
| `E-SYN-19` | **a symbol where a series goes on that begins no unit and no declaration** (`EXIT` behind a semicolon); the parser passes over it | parser | `tests/run/fail_cannot_parse.a68` |
| `E-SYN-20` | **a symbol behind a unit that cannot stand there** | parser | `tests/run/fail_jump_no_label.a68` |
| `E-SYN-21` | **a module indication is expected** (behind `MODULE`, `ACCESS`, or a comma of their lists) | parser | `tests/run/fail_module_nameless.a68` |
| `E-SYN-22` | **a collateral clause is expected behind `PAR` or `DPAR`** | parser | `tests/run/fail_par_collateral.a68` |
| `E-SYN-23` | **an enclosed clause is expected behind `ASYNC`, `ASSERT` or the list of an access clause** | parser | `tests/mod/access_no_clause.a68` |
| `E-SYN-24` | **a symbol that cannot stand in the clause of a format's unit** (`n (...)`, `f (...)`): `n (3 THEN 4)` | parser | `tests/run/fail_format_unit.a68` |
| `E-SYN-25` | **a language indication is expected behind `NEST`**: `C` or `PA68` | parser | `tests/run/fail_hole_bare.a68` |
| `E-SYN-26` | **the symbol of a formal hole is expected behind its language**: a string denotation | parser | `tests/run/fail_hole_bare.a68` |
| `E-SYN-27` | **a bold word where a primary stands that is no mode indication**: an operator (`a OF FOO`), which the message names as one since X157, or a word declared as neither ("not declared as a mode or an operator here") | parser | `tests/run/fail_operator_primary.a68` |
| `E-SYN-28` | **a symbol that begins no unit, where a unit or a declaration goes on with a unit** | parser | `tests/run/fail_unit_expected.a68` |
| `E-SYN-29` | **an enclosed clause is expected behind the declarer of a cast**; what a broken declaration leaves is often read so | parser | `tests/run/fail_cast_enclosed.a68` |
| `E-SYN-30` | **a dyadic operator for which no priority is declared** | parser | `tests/mod/hidden_priority.a68` |
| `E-SYN-31` | **a parameter identifier is expected in a routine text** (`(INT a, REAL) INT: a`) | parser | `tests/run/fail_parameter_identifier.a68` |
| `E-SYN-32` | **a label is expected behind `GOTO`** | parser | `tests/run/fail_jump_no_label.a68` |
| `E-SYN-33` | **text behind the end of the program** | parser | `tests/run/fail_union_broken.a68` |
| `E-SYN-34` | **commas mixed with semicolons, declarations, labels or completers in one clause, the in part of a conformity clause excepted**: units separated by commas are a collateral clause or the alternatives of a case clause (RR 3.1.1, 9.4.1) | parser | `tests/syntax/mixed_bad.a68` |
| `E-SYN-35` | **a declaration behind a label of the same serial clause** (RR 3.2.1.b); not said in a module's own prelude or postlude, which is no series and where the label is `E-SYN-54` (X220f) | parser | `tests/syntax/label_decl.a68` |
| `E-SYN-36` | **a `DPAR FOR` without a `TO` part**: its iterations are counted before the first begins (Foundation §5.6) | parser | `tests/syntax/dpar_for_bad.a68` |
| `E-SYN-37` | **a `DPAR FOR` with a `WHILE` part** | parser | `tests/syntax/dpar_for_bad.a68` |
| `E-SYN-38` | **an empty text**: a program is a clause | parser | `tests/run/fail_empty.a68` |
| `E-SYN-39` | **a mode or a priority declared twice in one range, or one bold word declared there as two of a mode, an operator and a module** | skeleton, link | `tests/run/fail_unique.a68` |
| `E-SYN-40` | **a priority whose number is not one digit from 1 to 9** | skeleton | `tests/run/fail_unique.a68` |
| `E-SYN-41` | **a clause that lacks a unit, or a completer that lacks its unit or its label**: an empty clause, nothing behind a comma, a label or `EXIT` (`SKIP` is the unit that does nothing); a unit or a declaration behind `EXIT` without a label, a declaration in front of `EXIT` (RR 3.2.1.b: a completer stands between a unit and a label definition; told at the `EXIT`, not in a module's own prelude or postlude, where `E-SYN-54` says it); a semicolon or a comma behind `EXIT`, a label or a separator, told at what stands before it (also at the end of a session's input); `EXIT`, a label or a comma at the end of a program written without `BEGIN` and `END` (X239) | parser | `tests/run/fail_series.a68` |
| `E-SYN-42` | **a clause that ends with a declaration** (RR 3.2.1.b) | parser | `tests/run/fail_series.a68` |
| `E-SYN-43` | **identity definitions and variable definitions behind one declarer** (RR 4.4.1.a, 4.8.1.a) | parser | `tests/run/fail_series.a68` |
| `E-SYN-44` | **`LONG` or `SHORT` before `BOOL`, `CHAR` or `VOID`, or before a declarer that is no single word**: a row, a name, a structure, a union, a routine (RR 10.2.2) | parser | `tests/run/fail_not_produced.a68` |
| `E-SYN-45` | **`SKIP` where an operand, a side of an identity relation or a secondary is expected**: it is a unit and nothing less (RR 5.1.A) | parser | `tests/run/fail_not_produced.a68` |
| `E-SYN-46` | **a picture with two patterns, or two pictures without a comma between them** (RR 10.3.4.1.1.a to c) | parser | `tests/syntax/format_bad.a68` |
| `E-SYN-47` | **a literal that follows a literal without a replicator between them** (RR 10.3.4.1.1.i) | parser | `tests/syntax/format_bad.a68` |
| `E-SYN-48` | **a frame, a replicator or a suppression formed against RR 10.3.4**: a replicator, a suppression or a marker where none can stand, a radix other than 2, 4, 8, 16 | parser | `tests/syntax/format_bad.a68` |
| `E-SYN-49` | **a pattern whose moulds are formed against RR 10.3.4**: digit frames where they are needed, one point frame, an exponent, the parts of a complex pattern (RR 10.3.4.2 to 10.3.4.7) | parser | `tests/syntax/format_bad.a68` |
| `E-SYN-50` | **a choice, format or general pattern formed against RR 10.3.4, or a dynamic replicator of several units** (RR 10.3.4.1.1.h, 10.3.4.8 to 10.3.4.10) | parser | `tests/syntax/format_bad.a68` |
| `E-SYN-51` | **a formal hole with one mark given twice** (`NEST BLOCKING BLOCKING C`; spec/foreign_interface.md section 2.1) | parser | `tests/syntax/hole_marks_bad.a68` |
| `E-SYN-52` | **a check pragmat that names no check or an unknown one**: `PR check LIST PR` takes the names that `--check` takes | coercion | `tests/run/fail_check_pragmat_name.a68` |
| `E-SYN-53` | **a reserved word of the extensions declared as a mode indication, an operator or a priority**: `DPAR`, `ASYNC`, `AWAIT`, `SNAPSHOT`, `FUT`, `PURE`, `VEC` (Foundation §1.7). A program of the Report is read with `--report` (`spec/vec.md` 9). The declaration behind the word is read on | parser | `tests/run/fail_vec_reserved.a68` |
| `E-SYN-54` | **a label definition or a completer directly in the prelude or the postlude of a module**: a completer is `EXIT`; prelude and postlude are sequences of declarations and units separated by go-on symbols, not series of the Report (Foundation §4.10, Amendment 4; D123, D124; X220f). A clause or a routine text inside either keeps its labels and completers (`BEGIN ... l: ... END`), and so do the inputs of a session, each the prelude of a module of its own | identification | `tests/mod/fail_module_labels.a68` |
| `E-SYN-55` | **bounds or `FLEX` in a declarer that `FUT` makes formal**: the declarer after `FUT` is formal in every context (Foundation §2.13.1, Amendment 4; D124), directly, in a field of a structure or the element of a row; a `REF`, `PROC`, `PURE PROC` or `UNION` inside keeps its own rule (`E-MODE-137`) | modes | `tests/run/fail_fut_declarers.a68` |
| `E-SYN-61` | **a declarer or a denotation with a size beyond those PA/68 provides**: more `LONG`s than `LONG LONG`, more `SHORT`s than `SHORT SHORT SHORT` (`BYTES`: than `SHORT SHORT`); the sizes are the target's, and `--fold-sizes` reads such a size as the longest or the shortest (decision D103; `spec/manifest.md` 2.6) | parser | `tests/run/fail_sizes_beyond.a68` |
| `E-SYN-62` | **the in part of a `CASE` clause that is a single unit or a series, or of a conformity clause that is no list of specified units**: a series (a semicolon, a declaration, a label, `EXIT`) or a single unit (taken under `--gnu`, D110), also behind `OUSE` (RR 3.4.1.g, 3.3.1.b; the brief form is `E-MODE-143`); a semicolon behind a specified unit of a conformity clause (RR 3.4.1.h, i) | parser | `tests/run/fail_case_series.a68` |
| `E-SYN-63` | **a label definition or a completer directly in an enquiry clause**: the enquiry of a choice clause (behind `IF`, `ELIF`, `CASE`, `OUSE`, the opening parenthesis of a brief form and `\|:`, also in a format's unit) and the `WHILE` part of a loop are series without labels (RR 3.4.1.c, 3.5.1.g), so nothing jumps back into an enquiry; told once a series, at the first; a clause enclosed in the enquiry keeps its labels (`IF (l: a; b) THEN`); judged only where the enquiry ended at its own closer (`THEN`, `IN`, `DO`, the bar: a forgotten `THEN` or `DO` is told as `E-SYN-10`) and the parser has said nothing in it but `E-SYN-35` (X239) | parser | `tests/run/fail_enquiry_label.a68` |
| `E-SYN-56` | **a specified unit in the out part of a choice clause** (`(u \| (REAL r): ROUND r \| (INT i): i)`, behind `OUT` or `ELSE`): the out part is a serial clause (RR 3.4.1.l), and a further specified unit stands behind a comma in the in part or behind `\|:` and an enquiry (RR 3.4.1.h, i; X188) | parser | `tests/run/fail_out_specified.a68` |
| `E-SYN-58` | **a stack pragmat whose size is no size or lies outside its limits**: `PR main stack SIZE PR`, `PR task stack SIZE PR`. A size is digits, a point and digits allowed, then `K`, `M`, `G` or `T` (without them bytes), from 64K to 1T (X210, D117) | coercion | `tests/run/fail_stack_pragmat_size.a68` |
| `E-SYN-57` | **a `PAR` or a `DPAR` without two units or more separated by commas**: its parentheses (or `BEGIN` ... `END`) hold a single unit or a series (RR 3.3.1.c for `PAR`, X219; Foundation §5.5, annex A-37 for `DPAR`, X204) | parser | `tests/run/fail_dpar_units.a68` |
| `E-SYN-59` | **`PURE PROC f := ...` or `PURE PROC` behind a generator** (`LOC PURE PROC f ...`): the abbreviated `PURE PROC` form is an identity declaration's without a generator (Foundation §2.13, the qualified declarations); a variable of a pure routine mode has the qualified mode in its declarer, `PURE PROC (INT) INT f := ...` (the `PURE` went nowhere, and behind a generator the words were read as a generator: X211) | parser | `tests/run/fail_pure_proc_variable.a68` |
| `E-SYN-60` | **a generator before an identity definition**: `LOC`, `HEAP` or `VEC` (`LOC INT x = 3`, `HEAP PROC f = INT: 1`): an identity declaration has a formal declarer and no generator (RR 4.4.1.a, c), and the word went nowhere; once a declaration, at the generator, and not behind another syntax error of the declaration (`E-SYN-43`, a declarer the parser cannot read); behind `PURE PROC` it is `E-SYN-59` (X219) | parser | `tests/run/fail_generator_identity.a68` |

## Identification (`E-ID`)

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-ID-1` | **a mode indication that is not declared**; where a module of the library publicizes it, the message names the module and its access clause (by the index beside the modules: `doc/modules.md`, "The hint for a name that is not declared"; `tests/run/fail_library_hint_mode.a68`) | modes | `tests/mod/hidden_mode.a68` |
| `E-ID-2` | **an identifier that is not declared**; where a module of the library publicizes it, the message names the module and its access clause, as for `E-ID-1` (`tests/run/fail_library_hint.a68`) | identification | `tests/ident/scopes.a68` |
| `E-ID-3` | **an identifier or a label declared twice in one range** | identification | `tests/run/fail_unique.a68` |
| `E-ID-4` | **a label that is not declared**, the target of a `GOTO` | identification | `tests/run/fail_goto_undeclared.a68` |
| `E-ID-5` | **an operator declared with no operand or with more than two** | identification | `tests/run/fail_operator_form.a68` |
| `E-ID-6` | **an operator declared with one operand whose symbol is dyadic only**: it begins with `<`, `>`, `/`, `=` or `*` (RR 9.4.2.1) | identification | `tests/run/fail_operator_form.a68` |
| `E-ID-7` | **two operators of one symbol in one range whose operands are firmly related**: a formula could mean either (RR 7.1.1; a union is related by any one of its constituents, 7.1.1.k, l: `UNION (INT, BOOL)` and `UNION (INT, CHAR)`, X219) | identification | `tests/run/fail_operators_related.a68` |

## Modes and coercions (`E-MODE`)

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-MODE-1` | **`FUT M` where `M` is not shareable** (Foundation §2.13.2), told at the declarer that writes it (until X157 at the first line of the standard prelude) | modes | `tests/run/fail_fut_codes.a68` |
| `E-MODE-2` | **a mode that is not well formed, other than one defined only by itself** (RR 7.4), also through `FUT` or `PURE PROC` (Foundation §2.13.2) | modes | `tests/run/fail_union_cycle.a68` |
| `E-MODE-3` | **an unqualified routine value where a `PURE PROC` is required**: nothing coerces into `PURE PROC` (Foundation §2.13.4); also the source of `PURE PROC m = ...` that is no routine text, which `PURE` does not qualify (Foundation §6.3; X211) | coercion | `tests/coerce/qualified_bad.a68` |
| `E-MODE-4` | **transput of a value whose mode contains `FUT` or `PURE PROC`** (Foundation §2.13.7) | coercion | `tests/coerce/qualified_bad.a68` |
| `E-MODE-5` | **an ambiguity of coercion that the extensions bring** and the preference of Foundation §2.13.4.1 does not resolve. The coercer applies that preference (uniting into the qualified constituent before relaxing) and has no path that ends in an ambiguity | never issued | — |
| `E-MODE-101` | **`LONG` or `SHORT` before a declared mode indication, or before a standard one that has no sizes**: `STRING`, `SEMA`, `FILE` | modes | `tests/run/fail_mode_codes.a68` |
| `E-MODE-102` | **a mode indication defined only by itself** (`MODE A = A`) | modes | `tests/run/fail_mode_codes.a68` |
| `E-MODE-103` | **a union of one mode**: its constituents are equal (after deflexing), and a union is of two modes at least (RR 4.6.1.s) | modes | `tests/run/fail_union_one.a68` |
| `E-MODE-110` | **a unit whose mode cannot be coerced to the mode its position requires**; the message names both and the strength of the position | coercion | `tests/run/fail_rowing_flexible.a68` |
| `E-MODE-111` | **a hip that is not enclosed, where no strong position gives it a mode**: `SKIP`, `NIL`, a jump | coercion | `tests/run/fail_not_produced.a68` |
| `E-MODE-112` | **a clause whose alternatives cannot be balanced to one mode, or are all hips where no mode is required** (RR 3.2.1.e, 6.4) | coercion | `tests/run/fail_rowing_flexible.a68` |
| `E-MODE-113` | **no alternative of a clause can be coerced to the mode a meek or firm position requires** (`IF (b \| 1 \| 2) THEN`). Until X157 the same code was written where the mode of a declaration depends on itself: that is `E-MODE-146` | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-114` | **an operator for which two declarations apply to the operands** | coercion | `tests/run/fail_deflex_modules.a68` |
| `E-MODE-115` | **`NIL` where the mode required is no name** | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-116` | **the destination of an assignation is no name** | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-117` | **an identity relation without a name on either side, or between a name and what is no name of its mode** (RR 5.2.2) | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-118` | **an empty display, or `BEGIN END`, outside a strong position of a row mode** | coercion | `tests/run/fail_denotations.a68` |
| `E-MODE-119` | **a construct the coercion pass does not know**. A guard: behind an error of the parser, where other nodes stand where units belong, it is not said (X157; until then `a OF FOO` drew it), and without one every node has a handler | coercion | unreachable |
| `E-MODE-120` | **a selection from a value that is no structure** | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-121` | **a selection of a field the structure has not** | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-122` | **a call with another number of arguments than the routine has parameters** | coercion | `tests/mod/access_no_clause.a68` |
| `E-MODE-123` | **a trimmer as an argument of a call** (no `E-IR-3` behind it since X157) | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-124` | **a slice with another number of indexers than the row has dimensions** | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-125` | **a call or a slice of what is neither a routine with parameters nor a row** | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-126` | **`AWAIT` of a value that is no future** | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-127` | **no declaration of the operator applies to the modes of its operands** | coercion | `tests/run/fail_hidden_operator.a68` |
| `E-MODE-128` | **a collateral clause outside a strong position with a required mode** | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-129` | **a structure display with another number of units than the structure has fields** | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-130` | **a collateral clause where the mode required is neither a row nor a structure**, also as the operand of `LWB` or `UPB` among rows of other modes (a cast makes it a row) | coercion | `tests/run/fail_rows_display.a68` |
| `E-MODE-131` | **the enquiry of a brief choice clause yields neither `BOOL` nor `INT` nor a union** | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-132` | **the specification of a conformity alternative is no constituent of the union** | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-133` | **a structure display where a `FORMAT` is required**: a format is yielded by a format text only (RR 10.3.4.1.2) | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-134` | **`NIL` as an alternative of a clause whose yield is dereferenced**: it is a name and cannot be dereferenced (RR 5.2.4.1.a) | coercion | `tests/coerce/nil_value.a68` |
| `E-MODE-135` | **a selector twice in one structure** | modes | `tests/run/fail_unique.a68` |
| `E-MODE-136` | **a row without bounds in an actual declarer**: a variable or a generator needs them (RR 4.6.1.j), and so does the declarer of a mode declaration outside `REF`, unions and routine modes (RR 4.2.1.b; D121, X219) | modes | `tests/run/fail_declarer_bounds.a68` |
| `E-MODE-137` | **bounds or `FLEX` in a formal declarer that is not behind `FUT`, or bounds in a virtual declarer** (RR 4.6.1.b, g, k, l): a formal declarer specifies a deflexed mode, `FLEX` stands in an actual declarer and behind `REF` (X225c); a mode indication of a flexible mode (`STRING`) may stand there | modes | `tests/run/fail_declarer_bounds.a68` |
| `E-MODE-138` | **an incestuous union**: a constituent is a name or a parameterless routine of another, or of a union of the others (RR 4.7.1.f) | modes | `tests/run/fail_union_related.a68` |
| `E-MODE-139` | **a denotation that its mode cannot hold**: an integer or a real beyond its size, a bits denotation with more bits than its width | coercion | `tests/run/fail_denotations.a68` |
| `E-MODE-140` | **a digit of a bits denotation beyond its radix** | coercion | `tests/run/fail_denotations.a68` |
| `E-MODE-141` | **a declaration of a standard mode indication, such as `STRING` or `COMPL`** (`MODE STRING = ...`; RR 4.2.1.b) | modes | `tests/run/fail_not_produced.a68` |
| `E-MODE-142` | **a brief choice clause whose `\|:` continues it as a clause of another kind** (RR 3.4.1) | coercion | `tests/run/fail_brief_choice.a68` |
| `E-MODE-143` | **a brief clause over an integral enquiry without two units or more behind the first `\|`** (RR 3.4.1.g) | coercion | `tests/run/fail_brief_choice.a68` |
| `E-MODE-144` | **a brief clause over a united enquiry without specifications** (RR 3.4.1.b, i) | coercion | `tests/run/fail_brief_choice.a68` |
| `E-MODE-145` | **the name of a part of a flexible row is kept**: it is transient and is used where it stands (assigned to, sliced, selected from, dereferenced), never ascribed, assigned, passed, yielded, united or compared (RR 2.1.3.6.c) | coercion | `tests/run/fail_transient.a68` |
| `E-MODE-146` | **the mode of an identifier declared without a declarer depends on itself**: its unit needs the mode the declaration would give (`PROC f = g; PROC g = f`; X157, it was the second meaning of `E-MODE-113`) | coercion | `tests/run/fail_mode_cycle.a68` |
| `E-MODE-147` | **the source of a declaration without a declarer that is no routine, or no routine text where one is needed** (`PROC f = ...`, `PROC f := ...`, an operation without a plan): it is of no routine mode (`PROC n = 3`, `PROC v := 3`, `OP X = 3`, `PROC w = v` of a procedure variable `v`), or that is a routine but no routine text where a procedure variable or an operation is declared (`PROC g := p`, `OP Y = p`): such a declaration declares a routine, and its source is a routine text (RR 4.4.1.b, d, f; 4.5.1.c); PA/68 takes any routine as the source of an identity declaration (a second name, `spec/manifest.md` section 12). Not told behind an error of the parser or of the mode pass (X211) | coercion | `tests/run/fail_proc_source.a68` |

## The deterministic extensions (`E-CAP`, `E-EFF`, `E-PURE`)

A deterministic body is a unit of a `DPAR`, the body of a `DPAR FOR`, or an `ASYNC` clause (Foundation §5); a pure
routine text is one of mode `PURE PROC` (Foundation §6.2).

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-CAP-1` | **a free identifier in a body or a pure routine text whose mode is an unqualified routine, a format, or not shareable** (Foundation §5.3.4) | effects | `tests/effects/rejected.a68` |
| `E-CAP-2` | **a free identifier in a body that names a value that is not shareable, or `SNAPSHOT` of such a name or of what is no name** (Foundation §5.3.2) | coercion, effects | `tests/effects/rejected.a68` |
| `E-CAP-3` | **a jump that leaves a body or a pure routine**: a jump to a label outside it, the standard environment's `stop` and `fin` included (D114; tests/run/fail_stop_in_body.a68), or a jump where a pure routine is required (the routine would leave itself) | effects | `tests/effects/rejected.a68` |
| `E-CAP-4` | **an operator inside a body or a pure routine text that is neither `PURE OP` nor in the deterministic primitive set** (Foundation §5.12.1) | effects | `tests/effects/modop.a68` |
| `E-CAP-5` | **a capture of a declaration that is not complete when the body starts** (Foundation §5.3.2a) | effects | `tests/effects/rejected.a68` |
| `E-EFF-1` | **a captured identifier used as a name inside a body, or a variable applied in a bound of a mode declared outside the body and applied in it**: inside the body it is a value (rule C2), also where a choice clause yields it; and in every bound that applying such a mode elaborates: through the generators of its plain bounds, the bounds and fields of their declarers, flexible rows, every dimension, at any depth (X200, `bound_reach`: the error stands at the body's own application and names both modes) | coercion, effects | `tests/effects/modbody.a68` |
| `E-EFF-2` | **transput, or a value of a transput mode or a format, inside a body or a pure routine text**: a call of a transput routine or such a routine applied as a value (X204), a value of a transput mode (`FILE`, `CHANNEL`, or a structure, row, union or name that holds one; also voided, as a voided `stand out`; a routine on a `FILE` holds none: X219), a format | effects | `tests/effects/rejected.a68` |
| `E-EFF-3` | **a `SEMA` value or operation inside a body or a pure routine text** | effects | `tests/effects/rejected.a68` |
| `E-EFF-4` | **a routine not known to be pure that is called, applied or handed on in a body or a pure routine text, or a variable of the standard environment or a hole onto C there**: a routine not of a `PURE PROC` mode, a routine of the standard environment outside the deterministic primitive set, called or applied as a value (a call through a second name, a parameter or a selection would not be checked: X204), in a pure routine text a call or a deproceduring of a routine the text may have received: its parameter or a second name of it, what a name refers to, a conformity identifier, a field or an element of a value, the yield of a call whose routine is no routine text of the pure text all of whose yields it can see (a yield is judged by the text, not by the call), or one given to a routine of the text's own that may call it (D116, X205), a call whose primary is no identifier (a clause, a call) where it may yield such a routine, in a deterministic body as in a pure routine text (X209), a variable of the standard environment, a hole onto C that is not marked `PURE` | effects | `tests/effects/boundscall.a68` |
| `E-EFF-5` | **a `PAR` clause inside a body or a pure routine text** | effects | `tests/effects/rejected.a68` |
| `E-EFF-6` | **the result of a `DPAR`, a `DPAR FOR` or an `ASYNC` is not shareable** | effects | `tests/effects/rejected.a68` |
| `E-EFF-7` | **a `DPAR`, a `DPAR FOR` or an `ASYNC` where no strong position gives its mode, or a `DPAR` that is voided** (Foundation §5.5) | coercion | `tests/effects/rejected.a68` |
| `E-EFF-8` | **`FUT VOID`** (Foundation §2.13.2), told at the declarer that writes it (until X157 at the first line of the standard prelude) | modes | `tests/run/fail_fut_codes.a68` |
| `E-EFF-9` | **an access clause that invokes a module inside a body or a pure routine text** | effects | `tests/mod/invoke_refused.a68` |
| `E-EFF-100` | **a mode declared outside an `ASYNC` clause or a pure routine text and applied inside it, a bound of which is elaborated as a routine of its own**: the bound declares, loops, generates locally, holds a routine text or applies its own mode again. A plain bound that leads to such a one counts too. Declare the mode inside, or name the bound's value before the mode. A unit of a `DPAR` and the body of a `DPAR FOR` may apply such a mode | effects | `tests/run/fail_bound_body.a68` |
| `E-PURE-1` | **a free identifier of a name applied in a pure routine text, or in a bound of a mode applied there**, also under `SNAPSHOT` (Foundation §6.2.1), and in every bound that applying a mode in the text elaborates, at any depth (X27, X200) | effects | `tests/effects/modvar.a68` |
| `E-PURE-2` | **a pure routine text that applies a declaration not ready when the text is elaborated**: a routine declared behind it among others (Foundation §6.2.2) | effects | `tests/effects/rejected.a68` |
| `E-PURE-3` | **a recursive dependency outside a permitted closure group** (Foundation §6.2.3) | effects | `tests/effects/rejected.a68` |
| `E-PURE-4` | **an operator family that differs by reference layers alone** (Foundation §2.13.5.1). Retired by decision D66: the Report's own rules leave it nothing to find (`E-ID-7` in one range, hiding across ranges; spec/manifest.md section 12) | retired | — |

## Modules (`E-MOD`)

The module facility is Lindsey and Boom's (spec/modules.md, Companion M); its section 8 lists the codes.

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-MOD-1` | **a word of the module facility used as an indication** while the facility is enabled: where a mode indication, an operator or a priority is declared (X156; it was `E-SYN-14`). The tools reserve the module words unless `--report` is given (`pa68lex` also without `--no-modules`), and then the facility is disabled | parser | `tests/run/fail_vec_reserved.a68` |
| `E-MOD-2` | **a module, or the object of one compiled apart, that is not found**: one that is accessed and that no range around the access clause declares, no revelation there reveals, no packet declares and no file defines (the message names the directories looked in); at the link of a program (the wrappers `pa68nc`, `pa68cc`), no object of a module compiled separately was given (M3) | identification, link | `tests/mod/missing.a68` |
| `E-MOD-3` | **two modules of one revelation reveal declarations that are not independent**: one bold word, or operators of one symbol with firmly related operands | identification, link | `tests/mod/revealed_twice.a68` |
| `E-MOD-4` | **an import list of what the module does not publicize**. Import lists are not built (spec/modules.md section 10) | never issued | — |
| `E-MOD-5` | **a Report-profile unit that accesses qualified publicized indicators**. A program of the Report profile (`--report`, X155) accesses no module | never issued | — |
| `E-MOD-6` | **a declaration directly in a module's postlude, or units separated by commas in its prelude or its postlude**: a prelude is declarations and units, a postlude units, each separated by go-on symbols (Lindsey and Boom 4.9.1.e, f; Foundation §4.10; X220a, X220f). A label or a completer there is `E-SYN-54` | identification | `tests/mod/fail_postlude_series.a68` |
| `E-MOD-7` | **`PUB` where nothing can be publicized**: outside a module prelude's own range, in the revelation of an access clause, before the module of a packet | identification, link | `tests/mod/public_access.a68` |
| `E-MOD-8` | **modules that access each other in a cycle** | identification, link | `tests/mod/cycle.a68` |
| `E-MOD-9` | **a module compiled apart whose interface is missing, or whose interface or object is not the one the rest was compiled against** (M3, spec/modules.md 10): at compile time an interface requires a module whose interface found has another digest, or a packet compiled for linking (or an interface's requirement) names a module of which no interface is found on the search path; at the link (the wrappers) an object compiled against another interface of a module than the object given, or a module's object given to the link of a program that was not compiled against its interface | link | `tests/sep/linkage/run.sh` |
| `E-MOD-10` | **a trust status the accessor's options do not permit**. Trust is not built | never issued | — |
| `E-MOD-11` | **a particular program given beside the program** (with `--prelude`): a program has one, the unit the command line names as its operand (Lindsey and Boom 10.6.2.a; X220a). A compilation whose last unit is a module has none, and is taken: a module compiled for itself (spec/modules.md 10) | link | `tests/mod/fail_given_program.a68` |
| `E-MOD-12` | **a module indication declared twice**: by two packets of a program, or twice in one range | identification, link | `tests/mod/declared_twice.a68` |
| `E-MOD-13` | **the pragmat `PR stop: revoke PR` in a packet that is not the particular program** (Companion M §3.4 (8)) | effects | `tests/mod/stray_pragmat.a68` |
| `E-MOD-14` | **a module invoked, or a mode of a module applied, where PA/68 does not support it**: an access clause that invokes a module where the implementation cannot yet let it (the message says why: in the text of a parallel constituent; directly in a format text or a bound, with no routine text, loop or label between; a bound of a mode of a module on the stack that is elaborated as a routine, applied in the text of another module on the stack); no rule of the facility; (M3) a module compiled separately that the clause would invoke elsewhere than once in the particular program (in a routine, a loop, behind a label, in a module's text, with a module on the stack), or that a packet compiled for linking would invoke: only an access clause of the particular program that is elaborated once invokes it | effects, lowering | `tests/mod/invoke_refused.a68` |
| `E-MOD-15` | **a module declared in a range of a session's input, or of a module compiled for itself**: no access clause invokes there; no rule of the facility. A packet compiled for linking (M3) is invoked by the program's access clause and its modules of ranges are taken | effects | `tests/repl/localmod.in` |
| `E-MOD-20` | **an interface that this compilation cannot use** (M3): written by another compiler, its object made by another engine or for another target, compiled against another standard environment (the remedy is to compile the module again); or a module whose key (its base name) has the number of another module's of the program, by which their objects tell their positions apart (rename one) | link | `tests/sep/linkage/run.sh` |
| `E-MOD-21` | **a packet that cannot be compiled apart: no module text, several modules, too many nodes, or a declaration that an interface cannot describe**. What an interface does not describe: a mode whose bound is elaborated as a routine of its own (`bound_facts`: it declares, loops, generates locally, holds a routine text or applies its own mode again), a module that the module publicizes; a second name of a routine whose mode cannot be written as a declarer (a mode that holds itself: X211); and a compilation of more nodes than an object's positions hold (2^21: no test makes one) | interfaces | `tests/sep/refusals/run.sh` |
| `E-MOD-16` | **a unit that defines `STANDARD`, `GA68` or `JIT` given otherwise than with `--standard`**, the program included | link | `tests/mod/fail_given_standard.a68` |
| `E-MOD-17` | **a unit given with `--standard` that defines none of `STANDARD`, `GA68`, `JIT`** | link | `tests/mod/fail_standard_given.a68` |
| `E-MOD-18` | **an access clause that names `STANDARD` or `GA68`**: the standard environment is no module to access, what it declares is seen everywhere | identification | `tests/mod/standard_named.a68` |
| `E-MOD-19` | **a module hidden by a mode indication, an operator or a priority of the same bold word** that a range around the access clause declares, or that a revelation around it reveals (X220c) | identification | `tests/mod/fail_hidden_operator.a68` |
| `E-MOD-22` | **a `POSTLUDE` in an input of a session**: an input is a declaration or a unit, and the clause behind the word would be the postlude of the module the session makes of it (X184) | identification | `tests/repl/input_postlude.in` |

## The foreign interface (`E-FFI`)

spec/foreign_interface.md section 10 lists the codes; a hole is `NEST C "symbol"` (section 2).

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-FFI-1` | **a formal hole outside a strong position with a required mode** | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-2` | **a hole onto C whose mode has no C type, or is not that of the object or the address it names**: the mode required, a parameter, the result; an object's value where its address (`&`) is meant, or the other way round | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-3` | **foreign code that keeps the address of storage lent to it beyond the call**. Not checkable: such a program is undefined (spec/foreign_interface.md section 3) | never issued | — |
| `E-FFI-4` | **a hole onto C without `PURE` where a `PURE PROC` is required** (`NEST PURE C` says it) | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-5` | **a hole marked `PURE` that is not a C function required as a pure routine** | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-6` | **a hole marked both `PURE` and `BLOCKING`** | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-7` | **a hole that names a language other than `C` and `PA68`** | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-8` | **an intrinsic of the standard environment outside it**: `NEST PA68` in any other unit, but for `callback` and `release callback` | coercion | `tests/coerce/intrinsic_bad.a68` |
| `E-FFI-9` | **the symbol of a hole onto C that is not a C identifier** of fewer than 4096 characters, with `&` before it for an object's address | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-10` | **a link pragmat that names no library** in the form of section 7 (`PR link "name" PR`, fewer than 4096 characters) | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-11` | **`BLOCKING` where the standard prelude given has not the two routines the call is made between** (`pa68_blocking_begin`, `pa68_blocking_end`) | lowering | `tests/ir/foreign_blocking.a68` |
| `E-FFI-12` | **`BLOCKING` on a hole that is no C function required as a routine**: an intrinsic, an object | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-13` | **a vector kernel of the runtime applied outside the modules of the library**: `pa68_vec_...` | coercion | `tests/run/fail_kernel.a68` |
| `E-FFI-14` | **a routine parameter of a hole marked `PURE` that is no pure routine**: a pure C function calls back on the task that calls it (X215) | coercion | `tests/run/fail_callback_modes.a68` |
| `E-FFI-15` | **the intrinsic `callback` or `release callback` in a declaration of another shape than its own**: it is the body of a routine text of one parameter that an identity declaration declares (not an operation's), a routine C may call, yielding `FOREIGN`, respectively of one `FOREIGN` parameter yielding `VOID` (X215c) | coercion | `tests/run/fail_callback_durable.a68` |
| `E-FFI-16` | **a pending part that does not fit** (D120): on a hole that is no C function given routines, more units than routine parameters, a unit that needs an environ, a routine that yields `VOID` or a structure (X215) | coercion | `tests/run/fail_callback_modes.a68` |
| `E-FFI-17` | **the symbol of a hole onto C of a form the compilers give a program's own routines, frames and tables**, global or local to the object (the program's own definition would answer it, X235). The native text, `pa_` or an attempt's `pa_a1_` before: `r1`, `r1_tag`, `g`, `g1`, `s1_2`, `th1`, `map1`, `cba1`, `cbi1`, `vb1`, `desc_1`, `fields_1`, `offsets_1`, `name_1`, `vecsites_1`, `vecuses_1`, `vecprofiles_1`, `digest_1`, `entry`, `level_check`, `globals`, `npos`, `npos_count`, `unit_name`, `native_entry`, `native_globals`, `native_global_count`, `native_checks`, `program`, `pos`, `unit_checks_of`; the C text: `r1`, `th1`, `g1`, `str1`, `str_1_2n`, `str_1_2v`, `copy_1`, `assign_1`, `init_1`, `variant_1`, `scope_1`; a separately compiled module: anything that begins `pa68m_`, `pa68d_`, `pa68n_` (1 stands for any number) | coercion | `tests/run/fail_emitter_names.a68` |

## The intermediate representation (`E-IR`)

Most of these are faults of the compiler: a program that draws one where the front end said nothing has met a
defect, and the line is worth a report. `E-IR-6` is a refusal of what is not built (`E-IR-5` was one until it was
built, and is retired). Behind an error of the front end nothing is lowered
(X188; before, the lowering ran on with what the error left, and said `E-IR-3` behind `E-MODE-123` until X157): none
of these is said there, and the dump of a refused program's IR is empty (`tests/ir/refused.a68`).

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-IR-1` | **the verifier found the intermediate representation inconsistent**: a fault of the compiler, which no program reaches (a guard). It is written `TOOL: error E-IR-1: IR fault at instruction N: MESSAGE` (since X157; it had no code), only where the front end found nothing, and the tool ends with 70 (it ended with 3) | verifier | unreachable |
| `E-IR-2` | **an identifier whose declaration has no place yet where the lowering applies it**: a fault, which no program reaches (a guard; behind an error of the identification or the effects pass it is not said) | lowering | unreachable |
| `E-IR-3` | **a node the lowering cannot lower**: a fault, which no program reaches (a guard). Behind an error of any pass of the front end it is not said (X157; until then `print (p (1 : 2))` drew it behind `E-MODE-123`) | lowering | unreachable |
| `E-IR-4` | **a routine reaches a declaration outside its necessary environ**: a dependency the scope pass missed, a fault, which no program reaches (a guard) | lowering | unreachable |
| `E-IR-5` | **a unit of a `DPAR` that is itself a routine text**: was not implemented. Retired by M2e (2026-11-27): such a unit yields the routine its text makes, as any other unit (`tests/run/dpar_text_units.a68`) | retired | — |
| `E-IR-6` | **the standard prelude given lacks a routine that the revocation of modules needs**: those for the postludes pending and for a stop that revokes (`rt/prelude/modules.a68`) | lowering | `tests/ir/standard/postlude.a68` |
| `E-IR-7` | **an invocation of a module, or a declaration or a routine of a module on the stack, that is not at hand where it is needed**: a declaration that is applied, a module invoked on the stack without its routine, or an access clause that invokes for the run outside the program's routine: faults, which no program reaches (a guard; behind an error of the identification or the effects pass it is not said) | lowering | unreachable |
| `E-IR-8` | **an identifier or a mode whose mark of elaboration is tested before its clause is lowered** (an application before its declaration): a fault, which no program reaches (a guard; behind an error before it is not said) | lowering | unreachable |
| `E-IR-9` | **a routine of a bound that is not at hand where a body applies its mode**, and nothing was refused: the effects pass and the lowering disagree on what applying the mode brings, a fault, which no program reaches (a guard; until X200's repair a skip, which read a bound of 5 as 0) | lowering | unreachable |

## The bootstrap dialect (`E-BOOT`)

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-BOOT-1` | **a text that the neutralizer cannot write in the dialect GNU Algol 68 compiles**: a `DPAR FOR` that is not directly under a declarer, or not of the form `FOR id [FROM u] [BY u] TO u DO body OD` (`doc/bootstrap.md`) | neutralizer | `tests/boot/refused/dpar_for.a68` |

## The runtime's own diagnostics (`E-RT`)

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-RT-1` | **a replayed run that takes another action than the one recorded** (spec/observability.md, `PA68_REPLAY`). Recording and replay are not built | never issued | — |

## Warnings (`W-`)

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `W-abandoned-failure` | **a failure kept by a future that was never awaited**, listed at the end of the run under `PA68_DIAGNOSTICS=verbose` (spec/observability.md O-3.5). Not built: such failures are dropped without a word | never issued | — |
| `W-before` | **an application that is, or may be, reached before its declaration is elaborated**, directly, through calls of routines, or behind a jump that passes over the declaration, there also in a routine or module text applied behind the label, which may stand before the declaration (RR 4.8.2.b, 5.4.4.2, decision D80, X169): of an identifier, an operator, a module declared in a range (the module's name in an access clause that invokes it, or in the head of a module such a clause invokes: LB 3.6.2.b, X167), a mode whose bound is a routine of its own (an actual declarer, X153); through the declarer of a mode, which is elaborated where the mode is applied, by an actual declarer or by the declarer of another mode (X186: "through the mode"); a later input of a session that applies what a jump of an earlier input passed over gets no warning, the jump was compiled before it, and fails at the application with `F-undefined-value` (X202; a module's prelude defines no label: Foundation §4.10, `E-SYN-54`); the run fails there with `F-undefined-value` | effects | `tests/run/fail_before_own.a68` |
| `W-conformity` | **a conformity clause without `OUT` that names no alternative for a constituent of its union**: for such a value it yields `SKIP` (RR 3.4.2); `OUT SKIP` says that the omission is meant | coercion | `tests/coerce/conformity.a68` |
| `W-pragmat` | **a pragmat that the tools do not read** (they read `PR check LIST PR`, `PR link "name" PR`, `PR real exceptions ieee PR` or `trap`, `PR stop: revoke PR`, `PR main stack SIZE PR`, `PR task stack SIZE PR`): passed over (manifest 4.4, decision D96); for `PR profile ... PR` the message names `--report` | coercion | `tests/run/pragmat_unknown.a68` |
| `W-scope` | **a scope condition that is broken for certain or may be** (an assignation, a yield of a routine, a call, a formula, a clause, an alternative); the run checks it and fails with `F-scope` where it is | scope | `tests/scope/choice.a68` |
| `W-vec` | **a vector generator whose mode has no part that a device could hold** (a name, a routine, a row descriptor, a format, a file, a channel, a semaphore): it is a heap generator in effect (`spec/vec.md` 3) | coercion | `tests/run/vec.a68` |
| `W-stack` | **a stack pragmat that does not decide the size**: the particular program asks for less than another unit, whose size is taken (it names the unit and both sizes), or a stack pragmat in an input of a session or a module found for one, passed over because a session's stacks are fixed when it starts (X210, D117) | effects | `tests/mod/stack_below.a68` |
| `W-separator` | **a semicolon with no unit behind it**: before the closing symbol of a clause, or behind the last unit of a program written without `BEGIN` and `END` (RR 3.2.1.b): taken as if it were not there (decision D65) | parser | `tests/run/separator.a68` |

## Failures at run time (`F-`)

The code is `F-` and the failure class of spec/manifest.md section 7 with its blanks written as hyphens. Every
engine writes every class but `F-isolation`; a check that is switched off (`--check`, doc/options.md) makes its
failure the defined result it guards instead.

| Code | Meaning | Status | Shown by |
|---|---|---|---|
| `F-assertion` | **a call of `assert` whose condition is false**, a routine of the standard prelude (spec/observability.md O-4.3); it is always checked | 1 | `tests/run/holes_assert.a68` |
| `F-bounds` | **a subscript, a trim or a dimension outside its row, rows whose bounds differ where they must agree, or a text too long for `bytes pack`**: rows of other bounds assigned to a name that is not flexible; the rows of a display of rows with other bounds; a text too long for `bytes pack` (the `bounds` check) | 1 | `tests/run/fail_display_rows.a68` |
| `F-deadlock` | **every task of the program is halted at a `DOWN`, or a future awaits itself**, with no transput, future or call pending (Foundation §4.3) | 72 | `tests/run/fail_down_alone.a68` |
| `F-division-by-zero` | **a division by zero**: an integral one (`%`, `%*`, `MOD`, `OVER`); a real or a complex division by zero, also a real or complex number to a negative power whose power is zero (RR 10.2.3.5.g, 10.2.3.7.t divide 1 by it) and zero to a negative real power, under the `real` check (spec/manifest.md section 7, D95) | 1 | `tests/run/fail_backbook.a68` |
| `F-event-not-mended` | **an event routine of a file yields TRUE and has not mended the condition**: an event routine of a file yields TRUE where the condition it was called for holds again at the same position and nothing of the file has changed (its view by what it holds, position, logical end, what was written, its moods, its format), the format-end routine yields TRUE and gives the file no other format, whatever else it changed, or a format end is met again with nothing of the file changed since the last one (decision D118): the Report would ask it for ever (`doc/transput.md`, "An event routine that changes nothing"); positioned at the program's call of the transput or layout routine during which the event arose, the message naming the position in the file (Foundation 3.8) | 1 | `tests/transput/fail_not_mended_lfe.a68` |
| `F-implementation` | **a limit or a fault of the implementation that the program met, or a callback released or called where none can be**: a dimension with more than `max int` elements, a trim whose upper bound is no integer (spec/manifest.md section 10), a cancelled future awaited, a construct an engine does not generate; on the reference interpreter of a host whose `long double` is not the x87 format (the browser's, `doc/web.md`) the first `LONG` or `LONG LONG` real or complex number of the program's own text ("LONG REAL is not available here"), and there a call of a C function | 70 | `tests/run/fail_bounds_apart.a68` |
| `F-integral-overflow` | **an integral result its size cannot hold**, under the `overflow` check (without it the result wraps, decision D27) | 1 | `tests/run/wrapcheck.a68` |
| `F-isolation` | **a condition that a recorded mode of dynamic isolation checks at run time** (Foundation §5.14). The mode is optional and not built | never issued | — |
| `F-loop-step` | **a `DPAR FOR` whose step is zero** (Foundation §5.6) | 1 | `tests/run/fail_loop_step.a68` |
| `F-nil-dereference` | **`NIL` where the value it would refer to is needed**: it is dereferenced, sliced, selected from, or given to an operation that needs the name's referent (`LEVEL`) | 1 | `tests/run/fail_nil_slice.a68` |
| `F-real-exception` | **a real overflow or an invalid operation** (the square root or the logarithm of what has none among them), also in a part of a complex result (X221), under the `real` check (without it the IEEE 754 values propagate: `doc/floating.md`) | 1 | `tests/run/realexc.a68` |
| `F-resource-exhaustion` | **the stack, the memory or another resource of the machine is exhausted or lost, or a row is asked for beyond the address space**; the data stack is a stack too (spec/manifest.md section 10); in the browser's engine also the stack of the WebAssembly engine and its 4 GiB of memory (`doc/web.md`) | 71 | `tests/limits/recursion.a68` |
| `F-scope` | **a scope condition broken at run time**: a value assigned to a name of an older scope, a yield newer than the environ it leaves, the result of a future newer than its scope, an event routine or a format whose environ has ended (decisions D74, D76), a heap name given a local value (D63), a jump into a module prelude that is done | 1 | `tests/run/fail_event_value.a68` |
| `F-transput` | **a transput error** of the standard prelude: a file that is not open or not in the mood asked, a book in use, a write the system refuses (decision D73), a format that is undefined | 1 | `tests/run/fail_flush_closed.a68` |
| `F-undefined-value` | **an undefined value where it is detected**: `REPR` of an integer that is no character, an integer raised to a negative power (RR 10.2.3.3.p), a call of an undefined routine, `AWAIT` of a future that nobody gave a computation ("awaiting an undefined future", X227), an application before its declaration is elaborated, which the message names: "the identifier x is applied before its declaration is elaborated", "the operator %* ...", "the module M ...", "the mode M ..." (decision D80, X153) | 1 | `tests/run/fail_repr.a68` |
