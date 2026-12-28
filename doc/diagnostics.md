# The diagnostics: every code the tools say

Find the code of a message with your editor's or browser's search. Each family has a table with the condition, the pass
or the engine that tells it, and a test that shows it.

Codes with several cases have a section with examples:

| Codes | Chapter |
|---|---|
| `E-LEX`, `E-SYN`, `E-ID`, `E-MODE` | [Refused syntax and modes](diagnostics/syntax.md) |
| `E-CAP`, `E-EFF`, `E-PURE` | [Refused in deterministic bodies](diagnostics/bodies.md) |
| `E-MOD`, `E-FFI` | [Refused modules and calls of C](diagnostics/modules.md) |
| `W-`, `F-` | [Warnings and failures](diagnostics/runs.md) |

## How a message is written

### Refusals and warnings

A refusal or a warning of the compiler is one line on the standard error:

```text
FILE:LINE:COLUMN: error CODE: MESSAGE
FILE:LINE:COLUMN: warning CODE: MESSAGE
```

A position is a line and a column counted in characters. The message is for you to read. A script tests the code.

### Failures

A program that fails writes one line in the same form. The path of the task stands behind the message:

```text
FILE:LINE:COLUMN: error F-bounds: MESSAGE in task main
```

- A note follows for every `AWAIT` that the failure passed through: `FILE:LINE:COLUMN: note: propagated through AWAIT`.
- A failure for which no place in the program can be named is written `pa68: error F-...`:

| What failed | Code |
|---|---|
| a stack, memory or another resource of the system | `F-resource-exhaustion` |
| the output that was still held when the program ended | `F-transput` |
| a C function calls a routine it was given at a wrong time, or on a wrong thread | `F-implementation` |

spec/observability.md has the rules (O-2, O-3).

### Messages without a code

What a tool says about its command line has no code: an unknown switch, a file that cannot be opened, a text that cannot
be written. [How a command line is read](options.md#how-a-command-line-is-read) has those lines, and their status 2.

## What a code promises

The meaning, the class and the number of a code stay. A script that tests codes keeps working with later versions.

- **Meaning**: a code is told for the condition its title names, the words in bold in the tables, and for no other.
- **Class**: a refusal (`E-`), a warning (`W-`) or a failure (`F-`) stays one, and a failure keeps its status.
- **Number**: it is never given again. A code that is told no more stays in the tables, marked `retired`.

A refusal may be lifted. The program is then accepted, and the code is told in fewer programs or retired.
[Differences](differences.md) says what is refused only because PA/68 does not have it, and what to write instead.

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

`tests/codes.frozen` has a line for every code: its state, its status and its title. The tables of this file are held to
it: no code is removed, renumbered, or given to another condition or class.

The list grows by blocks, each with the name of the version that makes its codes. A new code goes into the last one. A
release closes its block.

## The status

| Said | By | Status |
|---|---|---|
| an `E-` code | the compiler, the engines, the wrappers `pa68nc` and `pa68cc` | 3; nothing of the program runs or is written |
| an `E-` code | the tools that dump a pass, the neutralizer | 3 |
| `E-IR-1`, where nothing else was found | every tool | 70 |
| a `W-` code | every tool | unchanged: the program is compiled and runs |
| an `F-` code | a program that runs | that of [its row](#failures-at-run-time-f-) |

- `pa68lex` ends with 70 where its own round trip fails.
- `pa68restyle` says nothing of the language. Its `--check` ends with 1 for a text that is not in the house style.

[Every status](options.md#the-status-a-tool-ends-with) is in the document on switches.

## The passes

The column "Said by" names the pass whose source writes a code.

The front end runs its passes behind an error too. So a broken text may draw codes of several passes, and the later ones
are often consequences of the first.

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
| verifier | `src/ir/ir.a68` | the intermediate representation, before any engine runs it | `pa68ir` |
| native emitter | `src/backend/amdsysv.a68` | the intermediate representation, into native text; its code is a refusal of what the text cannot hold | `pa68c --native` |
| interfaces | `src/backend/interfaces.a68` | the interface of a packet that is compiled for linking (spec/modules.md section 10) | `pa68c --module` |
| neutralizer | `src/boot/neutralize.a68` | [the bootstrap dialect](bootstrap.md) of the compiler's own sources | `pa68neutralize` |
| runtime | `rt/c/pa68ffi.c` | the signals that end a program | — |

## Lexical (`E-LEX`)

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-LEX-1` | **an indication spelled like a reserved word of the extensions, imported from a Report-profile unit**. Retired: a module is always read as extended text, and one that declares such a word is refused with `E-SYN-53` | retired | — |
| `E-LEX-100` | **a character that begins no symbol, or a malformed UTF-8 sequence** (spec/manifest.md 3.3, 4.1): [which](diagnostics/syntax.md#e-lex-100) | lexer | `tests/lex/lexerrors.a68` |
| `E-LEX-101` | **a string denotation that is not closed on its line** | lexer | `tests/lex/lexerrors.a68` |
| `E-LEX-102` | **a comment that is not closed**: `#`, `CO`, `COMMENT`, `{`, and `NOTE` with `--gnu` | lexer | `tests/lex/lexerrors.a68` |
| `E-LEX-103` | **a pragmat that is not closed** (`PR`, `PRAGMAT`) | lexer | `tests/run/fail_pragmat_open.a68` |
| `E-LEX-104` | **a bits denotation whose radix is not 2, 4, 8 or 16, or that has no digits** | lexer | `tests/lex/lexerrors.a68` |
| `E-LEX-105` | **a string break that is malformed, unknown, or denotes no character** (spec/manifest.md 3.4): an apostrophe inside a string is a break | lexer | `tests/lex/lexerrors.a68` |
| `E-LEX-106` | **a format text that is not closed** | lexer | `tests/run/fail_format_open.a68` |
| `E-LEX-107` | **a character that has no place in a format text** | lexer | `tests/syntax/format_bad.a68` |
| `E-LEX-108` | **a comment or a pragmat between `GO` and `TO`, or behind `LONG` or `SHORT`**: inside a mark of several words (RR 9.1.1.f) | lexer | `tests/lex/parted_marks.a68` |

## Syntax (`E-SYN`)

### Brackets

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-SYN-1` | **brackets nested deeper than the documented limit**: 1024 levels (spec/manifest.md section 10) | skeleton | `tests/run/fail_nesting.a68` |
| `E-SYN-2` | **a closing bracket without its opener** | skeleton | `tests/run/fail_closer.a68` |
| `E-SYN-3` | **a closing bracket that does not match its opener**; the message names both | skeleton | `tests/modes/unnamed.a68` |
| `E-SYN-4` | **a bracket that is not closed at the end of the text** | skeleton | `tests/run/fail_loop_unfinished.a68` |

### A symbol that is expected

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-SYN-10` | **one symbol was expected and another found**; the message names both. `:=` where `=` defines a mode, a priority or an operation is passed over, with the reason; so is [a word of the other choice clause](diagnostics/syntax.md#e-syn-10) | parser | `tests/run/fail_loop_headless.a68` |
| `E-SYN-11` | **`PURE` in a declarer otherwise than once before `PROC`** | parser | `tests/run/fail_mode_reserved.a68` |
| `E-SYN-12` | **a declarer is expected** | parser | `tests/syntax/declarer_expected.a68` |
| `E-SYN-13` | **a field selector is expected in a structure declarer** | parser | `tests/run/fail_union_broken.a68` |
| `E-SYN-14` | **a mode indication is expected** behind `MODE`, or a comma of its list. Before `=` another word is passed over; where no definition follows, the declaration ends | parser | `tests/run/fail_mode_reserved.a68` |
| `E-SYN-15` | **an operator is expected behind `OP` or `PRIO`**. Where nothing of a definition follows, the declaration ends, and the operation is not added | parser | `tests/run/fail_operator_expected.a68` |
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
| `E-SYN-27` | **a bold word where a primary stands that is no mode indication**: an operator (`a OF FOO`), which the message names as one, or a word that is declared as neither a mode nor an operator | parser | `tests/run/fail_operator_primary.a68` |
| `E-SYN-28` | **a symbol that begins no unit, where a unit or a declaration goes on with a unit** | parser | `tests/run/fail_unit_expected.a68` |
| `E-SYN-29` | **an enclosed clause is expected behind the declarer of a cast**; what a broken declaration leaves is often read so | parser | `tests/run/fail_cast_enclosed.a68` |
| `E-SYN-30` | **a dyadic operator for which no priority is declared** | parser | `tests/mod/hidden_priority.a68` |
| `E-SYN-31` | **a parameter identifier is expected in a routine text** (`(INT a, REAL) INT: a`) | parser | `tests/run/fail_parameter_identifier.a68` |
| `E-SYN-32` | **a label is expected behind `GOTO`** | parser | `tests/run/fail_jump_no_label.a68` |
| `E-SYN-33` | **text behind the end of the program** | parser | `tests/run/fail_union_broken.a68` |

### Clauses and declarations

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-SYN-34` | **commas mixed with semicolons, declarations, labels or completers in one clause, the in part of a conformity clause excepted**: units separated by commas are a collateral clause or the alternatives of a case clause (RR 3.1.1, 9.4.1) | parser | `tests/syntax/mixed_bad.a68` |
| `E-SYN-35` | **a declaration behind a label of the same serial clause** (RR 3.2.1.b). In a module's own prelude or postlude the label is `E-SYN-54` | parser | `tests/syntax/label_decl.a68` |
| `E-SYN-36` | **a `DPAR FOR` without a `TO` part**: its iterations are counted before the first begins (Foundation §5.6) | parser | `tests/syntax/dpar_for_bad.a68` |
| `E-SYN-37` | **a `DPAR FOR` with a `WHILE` part** | parser | `tests/syntax/dpar_for_bad.a68` |
| `E-SYN-38` | **an empty text**: a program is a clause | parser | `tests/run/fail_empty.a68` |
| `E-SYN-39` | **a mode or a priority declared twice in one range, or one bold word declared there as two of a mode, an operator and a module** | skeleton, link | `tests/run/fail_unique.a68` |
| `E-SYN-40` | **a priority whose number is not one digit from 1 to 9** | skeleton | `tests/run/fail_unique.a68` |
| `E-SYN-41` | **a clause that lacks a unit, or a completer that lacks its unit or its label** (RR 3.2.1.b): [cases](diagnostics/syntax.md#e-syn-41) | parser | `tests/run/fail_series.a68` |
| `E-SYN-42` | **a clause that ends with a declaration** (RR 3.2.1.b) | parser | `tests/run/fail_series.a68` |
| `E-SYN-43` | **identity definitions and variable definitions behind one declarer** (RR 4.4.1.a, 4.8.1.a) | parser | `tests/run/fail_series.a68` |
| `E-SYN-44` | **`LONG` or `SHORT` before `BOOL`, `CHAR` or `VOID`, or before a declarer that is no single word**: a row, a name, a structure, a union, a routine (RR 10.2.2) | parser | `tests/run/fail_not_produced.a68` |
| `E-SYN-45` | **`SKIP` where an operand, a side of an identity relation or a secondary is expected**: it is a unit and nothing less (RR 5.1.A) | parser | `tests/run/fail_not_produced.a68` |

### Formats

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-SYN-46` | **a picture with two patterns, or two pictures without a comma between them** (RR 10.3.4.1.1.a to c) | parser | `tests/syntax/format_bad.a68` |
| `E-SYN-47` | **a literal that follows a literal without a replicator between them** (RR 10.3.4.1.1.i) | parser | `tests/syntax/format_bad.a68` |
| `E-SYN-48` | **a frame, a replicator or a suppression formed against RR 10.3.4**: a replicator, a suppression or a marker where none can stand, a radix other than 2, 4, 8, 16 | parser | `tests/syntax/format_bad.a68` |
| `E-SYN-49` | **a pattern whose moulds are formed against RR 10.3.4**: digit frames where they are needed, one point frame, an exponent, the parts of a complex pattern (RR 10.3.4.2 to 10.3.4.7) | parser | `tests/syntax/format_bad.a68` |
| `E-SYN-50` | **a choice, format or general pattern formed against RR 10.3.4, or a dynamic replicator of several units** (RR 10.3.4.1.1.h, 10.3.4.8 to 10.3.4.10) | parser | `tests/syntax/format_bad.a68` |

### Extensions, modules, sizes and choice clauses

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-SYN-51` | **a formal hole with one mark given twice** (`NEST BLOCKING BLOCKING C`; spec/foreign_interface.md section 2.1) | parser | `tests/syntax/hole_marks_bad.a68` |
| `E-SYN-52` | **a check pragmat whose list is empty, or has an empty or an unknown name**: `PR check LIST PR` takes the names that `--check` takes | coercion | `tests/run/fail_check_pragmat_name.a68` |
| `E-SYN-53` | **a reserved word of the extensions declared as a mode indication, an operator or a priority**: [which, and `--report`](diagnostics/syntax.md#e-syn-53) | parser | `tests/run/fail_vec_reserved.a68` |
| `E-SYN-54` | **a label definition or a completer directly in the prelude or the postlude of a module** (Foundation §4.10): [what to write](diagnostics/syntax.md#e-syn-54) | identification | `tests/mod/fail_module_labels.a68` |
| `E-SYN-55` | **bounds or `FLEX` in a declarer that `FUT` makes formal** (Foundation §2.13.1): [example](diagnostics/syntax.md#e-syn-55) | modes | `tests/run/fail_fut_declarers.a68` |
| `E-SYN-56` | **a specified unit in the out part of a choice clause** (RR 3.4.1.l): [what to write](diagnostics/syntax.md#e-syn-56) | parser | `tests/run/fail_out_specified.a68` |
| `E-SYN-57` | **a `PAR` or a `DPAR` without two units or more separated by commas**: its parentheses, or `BEGIN` ... `END`, hold a single unit or a series (RR 3.3.1.c for `PAR`; Foundation §5.5, annex A-37 for `DPAR`) | parser | `tests/run/fail_dpar_units.a68` |
| `E-SYN-58` | **a stack pragmat whose size is no size or lies outside its limits**: [what a size is](diagnostics/syntax.md#e-syn-58) | coercion | `tests/run/fail_stack_pragmat_size.a68` |
| `E-SYN-59` | **`PURE PROC f := ...` or `PURE PROC` behind a generator** (Foundation §2.13): [what to write](diagnostics/syntax.md#e-syn-59) | parser | `tests/run/fail_pure_proc_variable.a68` |
| `E-SYN-60` | **a generator before an identity definition** (RR 4.4.1.a, c): [what to write](diagnostics/syntax.md#e-syn-60) | parser | `tests/run/fail_generator_identity.a68` |
| `E-SYN-61` | **a declarer or a denotation with a size beyond those PA/68 provides** (spec/manifest.md 2.6): [which there are, and `--fold-sizes`](diagnostics/syntax.md#e-syn-61) | parser | `tests/run/fail_sizes_beyond.a68` |
| `E-SYN-62` | **the in part of a `CASE` clause that is a single unit or a series, or of a conformity clause that is no list of specified units** (RR 3.4.1.g, h, i; 3.3.1.b): [what to write](diagnostics/syntax.md#e-syn-62) | parser | `tests/run/fail_case_series.a68` |
| `E-SYN-63` | **a label definition or a completer directly in an enquiry clause** (RR 3.4.1.c, 3.5.1.g): [where](diagnostics/syntax.md#e-syn-63) | parser | `tests/run/fail_enquiry_label.a68` |
| `E-SYN-100` | **units separated by commas where a series is due** (RR 3.2.1.b, 3.4.1.c, f, l, 3.5.1.g, h): [where, and what to write](diagnostics/syntax.md#e-syn-100) | parser, coercion | `tests/run/fail_series_commas.a68` |
| `E-SYN-101` | **`LONG` and `SHORT` in one size**, as in `LONG SHORT INT` (RR 1.2.1.C to F) | parser | `tests/run/fail_sizes_mixed.a68` |
| `E-SYN-102` | **specified units behind `THEN`**, as in `IF u THEN (INT i): i FI`: a conformity clause is written with `CASE` and `IN` (RR 3.4.1.f, h, i) | parser | `tests/run/fail_specified_then.a68` |

## Identification (`E-ID`)

[The hint](modules.md#the-hint-for-a-name-that-is-not-declared) in the messages of `E-ID-1` and `E-ID-2` comes from an
index beside the library's modules.

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-ID-1` | **a mode indication that is not declared**; where a module of the library publicizes it, the message names the module and its access clause | modes | `tests/mod/hidden_mode.a68` |
| `E-ID-2` | **an identifier that is not declared**; where a module of the library publicizes it, the message names the module and its access clause | identification | `tests/ident/scopes.a68` |
| `E-ID-3` | **an identifier or a label declared twice in one range** | identification | `tests/run/fail_unique.a68` |
| `E-ID-4` | **a jump to a tag that identifies no label**: none is declared, or a nearer declaration of the tag hides it (RR 7.2.1.a) | identification | `tests/run/fail_goto_undeclared.a68` |
| `E-ID-5` | **an operator declared with no operand or with more than two** | identification | `tests/run/fail_operator_form.a68` |
| `E-ID-6` | **an operator declared with one operand whose symbol is dyadic only**: it begins with `<`, `>`, `/`, `=` or `*` (RR 9.4.2.1) | identification | `tests/run/fail_operator_form.a68` |
| `E-ID-7` | **two operators of one symbol in one range whose operands are firmly related**: a formula could mean either (RR 7.1.1). A union is related by any one constituent: `UNION (INT, BOOL)` and `UNION (INT, CHAR)` | identification | `tests/run/fail_operators_related.a68` |

## Modes and coercions (`E-MODE`)

### Modes of the extensions

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-MODE-1` | **`FUT M` where `M` is not shareable** (Foundation §2.13.2), told at the declarer that writes it | modes | `tests/run/fail_fut_codes.a68` |
| `E-MODE-2` | **a mode that is not well formed, other than one defined only by itself** (RR 7.4), also through `FUT` or `PURE PROC` (Foundation §2.13.2) | modes | `tests/run/fail_union_cycle.a68` |
| `E-MODE-3` | **an unqualified routine value where a `PURE PROC` is required** (Foundation §2.13.4, §6.3): [more](diagnostics/syntax.md#e-mode-3) | coercion | `tests/coerce/qualified_bad.a68` |
| `E-MODE-4` | **transput of a value whose mode contains `FUT` or `PURE PROC`** (Foundation §2.13.7) | coercion | `tests/coerce/qualified_bad.a68` |
| `E-MODE-5` | **an ambiguity of coercion that the extensions bring** and the preference of Foundation §2.13.4.1 does not resolve: one operator needs the first operand made pure by its place, another the second. A cast says which is meant | coercion | `tests/run/fail_operands_by_position.a68` |

### Declared modes

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-MODE-101` | **`LONG` or `SHORT` before a declared mode indication, or before a standard one that has no sizes**: `STRING`, `SEMA`, `FILE` | modes | `tests/run/fail_mode_codes.a68` |
| `E-MODE-102` | **a mode indication defined only by itself** (`MODE A = A`) | modes | `tests/run/fail_mode_codes.a68` |
| `E-MODE-103` | **a union of one mode**: its constituents are equal (after deflexing), and a union is of two modes at least (RR 4.6.1.s) | modes | `tests/run/fail_union_one.a68` |

### Positions and balancing

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-MODE-110` | **a unit whose mode cannot be coerced to the mode its position requires**; the message names both and the strength of the position | coercion | `tests/run/fail_rowing_flexible.a68` |
| `E-MODE-111` | **a hip that is not enclosed, where no strong position gives it a mode**: `SKIP`, `NIL`, a jump | coercion | `tests/run/fail_not_produced.a68` |
| `E-MODE-112` | **a clause whose alternatives cannot be balanced to one mode, or are all hips where no mode is required** (RR 3.2.1.e, 6.4) | coercion | `tests/run/fail_rowing_flexible.a68` |
| `E-MODE-113` | **no alternative of a clause can be coerced to the mode a meek or firm position requires**: [example](diagnostics/syntax.md#e-mode-113) | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-114` | **an operator for which two declarations apply to the operands** | coercion | `tests/run/fail_deflex_modules.a68` |
| `E-MODE-115` | **`NIL` where no name is required**: where another mode is, and as a statement, which `--gnu` takes | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-116` | **the destination of an assignation is no name** | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-117` | **an identity relation without a name on either side, or between a name and what is no name of its mode** (RR 5.2.2) | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-118` | **an empty display, or `BEGIN END`, outside a strong position of a row mode** | coercion | `tests/run/fail_denotations.a68` |
| `E-MODE-119` | **a construct the coercion pass does not know**. A guard: behind an error of the parser it is not said, and without one every unit is known | coercion | unreachable |

### The parts of a construct

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-MODE-120` | **a selection from a value that is no structure** | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-121` | **a selection of a field the structure has not** | coercion | `tests/run/fail_coerce_codes.a68` |
| `E-MODE-122` | **a call with another number of arguments than the routine has parameters** | coercion | `tests/mod/access_no_clause.a68` |
| `E-MODE-123` | **a trimmer as an argument of a call** | coercion | `tests/run/fail_coerce_codes.a68` |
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

### Declarers, denotations and declarations

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-MODE-135` | **a selector twice in one structure** | modes | `tests/run/fail_unique.a68` |
| `E-MODE-136` | **a row without bounds in an actual declarer** (RR 4.6.1.j, 4.2.1.b): [what to write](diagnostics/syntax.md#e-mode-136) | modes | `tests/run/fail_declarer_bounds.a68` |
| `E-MODE-137` | **bounds or `FLEX` in a formal declarer that is not behind `FUT`, or bounds in a virtual declarer** (RR 4.6.1.b, g, k, l): [where they may stand](diagnostics/syntax.md#e-mode-137) | modes | `tests/run/fail_declarer_bounds.a68` |
| `E-MODE-138` | **an incestuous union**: a constituent is a name or a parameterless routine of another, or of a union of the others (RR 4.7.1.f) | modes | `tests/run/fail_union_related.a68` |
| `E-MODE-139` | **a denotation, or the replicator of a format, that its mode cannot hold**: an integer or a real beyond its size, a bits denotation with more bits than its width, a replicator beyond the integers | coercion | `tests/run/fail_denotations.a68` |
| `E-MODE-140` | **a digit of a bits denotation beyond its radix** | coercion | `tests/run/fail_denotations.a68` |
| `E-MODE-141` | **a declaration under the word of a standard mode, such as `STRING`**: of a mode, an operator, a priority or a module (RR 4.2.1.b, 9.4.2.2.b) | modes | `tests/run/fail_not_produced.a68` |
| `E-MODE-142` | **a brief choice clause whose `\|:` continues it as a clause of another kind** (RR 3.4.1) | coercion | `tests/run/fail_brief_choice.a68` |
| `E-MODE-143` | **a brief clause over an integral enquiry without two units or more behind the first `\|`** (RR 3.4.1.g) | coercion | `tests/run/fail_brief_choice.a68` |
| `E-MODE-144` | **a brief clause over a united enquiry without specifications** (RR 3.4.1.b, i) | coercion | `tests/run/fail_brief_choice.a68` |
| `E-MODE-145` | **the name of a part of a flexible row is kept**: it is transient and is used where it stands (assigned to, sliced, selected from, dereferenced), never ascribed, assigned, passed, yielded, united or compared (RR 2.1.3.6.c) | coercion | `tests/run/fail_transient.a68` |
| `E-MODE-146` | **the mode of an identifier declared without a declarer depends on itself**: its unit needs the mode that the declaration would give (`PROC f = g; PROC g = f`) | coercion | `tests/run/fail_mode_cycle.a68` |
| `E-MODE-147` | **the source of a declaration without a declarer that is no routine, or no routine text where one is needed** (RR 4.4.1.b, d, f; 4.5.1.c): [cases](diagnostics/syntax.md#e-mode-147) | coercion | `tests/run/fail_proc_source.a68` |
| `E-MODE-148` | **a value, or values that stand together, too large for an engine to lay out** (spec/manifest.md section 10): [which](diagnostics/syntax.md#e-mode-148) | lowering, native emitter | `tests/run/fail_large_values.a68` |
| `E-MODE-149` | **`VOID`, or an indication for it, where a mode is required** (RR 1.2.1.A, R): [where it may stand](diagnostics/syntax.md#e-mode-149) | modes | `tests/run/fail_void_mode.a68` |
| `E-MODE-150` | **a clause behind `OUSE` of another kind than the clause it continues** (RR 3.4.1.l, m): a case clause and a conformity clause | coercion | `tests/run/fail_ouse_kind.a68` |
| `E-MODE-151` | **a call whose actual parameters stand in brackets**, as in `f[3]` (RR 5.4.3.1.a) | coercion | `tests/run/fail_call_brackets.a68` |
| `E-MODE-152` | **the source of a `PURE OP` with a plan that is no routine text** (Foundation §1.6, §6.3): [what to write](diagnostics/syntax.md#e-mode-152) | coercion | `tests/run/fail_pure_op_source.a68` |

## The deterministic extensions (`E-CAP`, `E-EFF`, `E-PURE`)

A deterministic body is a unit of a `DPAR`, the body of a `DPAR FOR`, or an `ASYNC` clause (Foundation §5). A pure
routine text is one of mode `PURE PROC` (Foundation §6.2).

### Captures

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-CAP-1` | **a free identifier in a body or a pure routine text whose mode is an unqualified routine, a format, or not shareable** (Foundation §5.3.4) | effects | `tests/effects/rejected.a68` |
| `E-CAP-2` | **a free identifier in a body that names a value that is not shareable, or `SNAPSHOT` of such a name or of what is no name** (Foundation §5.3.2) | coercion, effects | `tests/effects/rejected.a68` |
| `E-CAP-3` | **a jump that leaves a body or a pure routine**: [`stop` and `fin` too](diagnostics/bodies.md#e-cap-3) | effects | `tests/effects/rejected.a68` |
| `E-CAP-4` | **an operator inside a body or a pure routine text that is neither `PURE OP` nor in the deterministic primitive set** (Foundation §5.12.1) | effects | `tests/effects/modop.a68` |
| `E-CAP-5` | **a capture of a declaration that is not complete when the body starts** (Foundation §5.3.2a) | effects | `tests/effects/rejected.a68` |

### Effects

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-EFF-1` | **a captured identifier used as a name inside a body, or a variable applied in a bound of a mode declared outside the body and applied in it**: [what to write](diagnostics/bodies.md#e-eff-1) | coercion, effects | `tests/effects/modbody.a68` |
| `E-EFF-2` | **transput, or a value of a transput mode or a format, inside a body or a pure routine text**: [which](diagnostics/bodies.md#e-eff-2) | effects | `tests/effects/rejected.a68` |
| `E-EFF-3` | **a `SEMA` value or operation inside a body or a pure routine text** | effects | `tests/effects/rejected.a68` |
| `E-EFF-4` | **a routine not known to be pure that is called, applied or handed on in a body or a pure routine text, or a variable of the standard environment or a hole onto C there**: [cases](diagnostics/bodies.md#e-eff-4) | effects | `tests/effects/boundscall.a68` |
| `E-EFF-5` | **a `PAR` clause inside a body or a pure routine text**, or as the clause after `ASYNC` (Foundation §5.8) | effects | `tests/effects/rejected.a68` |
| `E-EFF-6` | **the result of a `DPAR`, a `DPAR FOR` or an `ASYNC` is not shareable** | effects | `tests/effects/rejected.a68` |
| `E-EFF-7` | **a `DPAR`, a `DPAR FOR` or an `ASYNC` where no strong position gives a mode that it can have, or a `DPAR` that is voided** (Foundation §5.3.4, §5.5): [where they may stand](diagnostics/bodies.md#e-eff-7) | coercion | `tests/run/fail_strong_only.a68` |
| `E-EFF-8` | **`FUT VOID`** (Foundation §2.13.2), told at the declarer that writes it | modes | `tests/run/fail_fut_codes.a68` |
| `E-EFF-9` | **an access clause that invokes a module inside a body or a pure routine text** | effects | `tests/mod/invoke_refused.a68` |
| `E-EFF-100` | **a mode declared outside an `ASYNC` clause or a pure routine text and applied inside it, a bound of which is elaborated as a routine of its own**: [which bounds, and what to write](diagnostics/bodies.md#e-eff-100) | effects | `tests/run/fail_bound_body.a68` |

### Pure routine texts

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-PURE-1` | **a free identifier of a name applied in a pure routine text, or in a bound of a mode applied there** (Foundation §6.2.1): [what to write](diagnostics/bodies.md#e-pure-1) | effects | `tests/effects/modvar.a68` |
| `E-PURE-2` | **a pure routine text that applies a declaration not ready when the text is elaborated**: a routine declared behind it among others (Foundation §6.2.2) | effects | `tests/effects/rejected.a68` |
| `E-PURE-3` | **a recursive dependency outside a permitted closure group** (Foundation §6.2.3) | effects | `tests/effects/rejected.a68` |
| `E-PURE-4` | **an operator family that differs by reference layers alone** (Foundation §2.13.5.1). Retired: the Report's own rules leave it nothing to find (`E-ID-7` in one range, hiding across ranges; spec/manifest.md section 12), and the Foundation asks no test of it (§10.3.1) | retired | — |

## Modules (`E-MOD`)

The module facility is Lindsey and Boom's (Companion M, spec/modules.md). Section 8 there lists the codes.

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-MOD-1` | **a word of the module facility used as an indication**: [which words](diagnostics/modules.md#e-mod-1) | parser | `tests/run/fail_facility_words.a68` |
| `E-MOD-2` | **a module, or the object of one compiled apart, that is not found**: [where it is looked for](diagnostics/modules.md#e-mod-2) | identification, link | `tests/mod/missing.a68` |
| `E-MOD-3` | **two modules of one revelation reveal declarations that are not independent**: one bold word, or operators of one symbol with firmly related operands | identification, link | `tests/mod/revealed_twice.a68` |
| `E-MOD-4` | **an import list of what the module does not publicize**. Import lists are not built (spec/modules.md section 10) | never issued | — |
| `E-MOD-5` | **a Report-profile unit that accesses qualified publicized indicators**. A program of the Report profile (`--report`) accesses no module | never issued | — |
| `E-MOD-6` | **a declaration directly in a module's postlude, or units separated by commas in its prelude or its postlude** (Lindsey and Boom 4.9.1.e, f; Foundation §4.10): [more](diagnostics/modules.md#e-mod-6) | identification | `tests/mod/fail_postlude_series.a68` |
| `E-MOD-7` | **`PUB` where nothing can be publicized**: outside a module prelude's own range, in the revelation of an access clause, before the module of a packet | identification, link | `tests/mod/public_access.a68` |
| `E-MOD-8` | **a module that accesses itself, directly or through others** | identification, link | `tests/mod/cycle.a68` |
| `E-MOD-9` | **a module compiled apart whose interface is missing, or whose interface or object is not the one the rest was compiled against** (spec/modules.md 10): [cases](diagnostics/modules.md#e-mod-9) | link | `tests/sep/linkage/run.sh` |
| `E-MOD-10` | **a trust status the accessor's options do not permit**. An interface records trust, and no option refuses it | never issued | — |
| `E-MOD-11` | **a particular program given beside the program** (with `--prelude`): a program has one, the unit that the command line names as its operand (Lindsey and Boom 10.6.2.a). A compilation whose last unit is a module has none | link | `tests/mod/fail_given_program.a68` |
| `E-MOD-12` | **a module indication declared twice**: by two packets of a program, or twice in one range | identification, link | `tests/mod/declared_twice.a68` |
| `E-MOD-13` | **the pragmat `PR stop: revoke PR` in a packet that is not the particular program** (Companion M §3.4 (8)) | effects | `tests/mod/stray_pragmat.a68` |
| `E-MOD-14` | **a module invoked, or a mode of a module applied, where PA/68 does not support it**: [where](diagnostics/modules.md#e-mod-14) | effects, lowering | `tests/mod/invoke_refused.a68` |
| `E-MOD-15` | **a module declared in a range of a session's input, or of a module compiled for itself**: [why](diagnostics/modules.md#e-mod-15) | effects | `tests/repl/localmod.in` |
| `E-MOD-16` | **a unit that defines `STANDARD`, `GA68` or `JIT` given otherwise than with `--standard`**, the program included | link | `tests/mod/fail_given_standard.a68` |
| `E-MOD-17` | **a unit given with `--standard` that defines none of `STANDARD`, `GA68`, `JIT`** | link | `tests/mod/fail_standard_given.a68` |
| `E-MOD-18` | **an access clause that names `STANDARD` or `GA68`**: the standard environment is no module to access, what it declares is seen everywhere | identification | `tests/mod/standard_named.a68` |
| `E-MOD-19` | **a module hidden by a mode indication, an operator or a priority of the same bold word** that a range around the access clause declares, or that a revelation around it reveals | identification | `tests/mod/fail_hidden_operator.a68` |
| `E-MOD-20` | **an interface that this compilation cannot use**: [reasons, and what to do](diagnostics/modules.md#e-mod-20) | link | `tests/sep/linkage/run.sh` |
| `E-MOD-21` | **a packet that cannot be compiled apart: no module text, several modules, too many nodes, or a declaration that an interface cannot describe**: [which](diagnostics/modules.md#e-mod-21) | interfaces | `tests/sep/refusals/run.sh` |
| `E-MOD-22` | **a `POSTLUDE` in an input of a session**: an input is a declaration or a unit, and the clause behind the word would be the postlude of the module that the session makes of it | identification | `tests/repl/input_postlude.in` |
| `E-MOD-23` | **linked units whose records disagree on the manifest version or the memory-model mode** (spec/observability.md O-4.2): [where, and what to do](diagnostics/modules.md#e-mod-23) | link | `tests/sep/record/run.sh` |

## The foreign interface (`E-FFI`)

A hole is `NEST C "symbol"` (spec/foreign_interface.md section 2). Section 10 there lists the codes.

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-FFI-1` | **a formal hole outside a strong position with a required mode** | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-2` | **a hole onto C whose mode has no C type, or is not that of the object or the address it names**: [which](diagnostics/modules.md#e-ffi-2) | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-3` | **foreign code that keeps the address of storage lent to it beyond the call**. Not checkable: such a program is undefined (spec/foreign_interface.md section 3) | never issued | — |
| `E-FFI-4` | **a hole onto C without `PURE` where a `PURE PROC` is required** (`NEST PURE C` says it) | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-5` | **a hole marked `PURE` that is not a C function required as a pure routine** | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-6` | **a hole marked both `PURE` and `BLOCKING`** | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-7` | **a hole that names a language other than `C` and `PA68`** | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-8` | **an intrinsic of the standard environment outside it**: `NEST PA68` in any other unit, but for `callback` and `release callback` | coercion | `tests/coerce/intrinsic_bad.a68` |
| `E-FFI-9` | **the symbol of a hole onto C that is not a C identifier** (in the form of spec/foreign_interface.md section 2), with `&` before it for an object's address: [how long](#a-name-for-c) | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-10` | **a link pragmat that names no library** in the form of spec/foreign_interface.md section 7: `PR link "name" PR` | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-11` | **`BLOCKING` where the standard prelude given has not the two routines the call is made between** (`pa68_blocking_begin`, `pa68_blocking_end`) | lowering | `tests/ir/foreign_blocking.a68` |
| `E-FFI-12` | **`BLOCKING` on a hole that is no C function required as a routine**: an intrinsic, an object | coercion | `tests/run/fail_foreign.a68` |
| `E-FFI-13` | **a vector kernel of the runtime applied outside the modules of the library**: `pa68_vec_...` | coercion | `tests/run/fail_kernel.a68` |
| `E-FFI-14` | **a routine parameter of a hole marked `PURE` that is no pure routine**: a pure C function calls back on the task that calls it | coercion | `tests/run/fail_callback_modes.a68` |
| `E-FFI-15` | **the intrinsic `callback` or `release callback` in a declaration of another shape than its own**: [their shapes](diagnostics/modules.md#e-ffi-15) | coercion | `tests/run/fail_callback_durable.a68` |
| `E-FFI-16` | **a pending part that does not fit**: [cases](diagnostics/modules.md#e-ffi-16) | coercion | `tests/run/fail_callback_modes.a68` |
| `E-FFI-17` | **the symbol of a hole onto C of a form the compilers give a program's own routines, frames and tables**: [the forms](diagnostics/modules.md#e-ffi-17) | coercion | `tests/run/fail_emitter_names.a68` |

### A name for C

A symbol or a library's name has fewer than 4096 characters.

## The intermediate representation (`E-IR`)

These are faults of the compiler, but for `E-IR-6`, which refuses what the prelude given cannot do. If a program draws
one and the compiler said nothing else, please report the line.

They are guards: no program is known to reach one. Behind an error of the front end nothing is lowered, so none is said
there, and the dump of a refused program's IR is empty.

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-IR-1` | **the verifier found the intermediate representation inconsistent**: `TOOL: error E-IR-1: IR fault at instruction N: MESSAGE`. The tool ends with 70 | verifier | unreachable |
| `E-IR-2` | **an identifier whose declaration has no place yet where the lowering applies it** | lowering | unreachable |
| `E-IR-3` | **a node the lowering cannot lower** | lowering | unreachable |
| `E-IR-4` | **a routine reaches a declaration outside its necessary environ**: a dependency that the scope pass missed | lowering | unreachable |
| `E-IR-5` | **a unit of a `DPAR` that is itself a routine text**. Retired: such a unit yields the routine that its text makes, as any other unit | retired | — |
| `E-IR-6` | **the standard prelude given lacks a routine that the revocation of modules needs**: those for the postludes pending and for a stop that revokes (`rt/prelude/modules.a68`) | lowering | `tests/ir/standard/postlude.a68` |
| `E-IR-7` | **an invocation of a module, or a declaration or a routine of a module on the stack, that is not at hand where it is needed**: [which](#e-ir-7) | lowering | unreachable |
| `E-IR-8` | **an identifier or a mode whose mark of elaboration is tested before its clause is lowered**: an application before its declaration | lowering | unreachable |
| `E-IR-9` | **a routine of a bound that is not at hand where a body applies its mode**: the effects pass and the lowering disagree on what applying the mode brings | lowering | unreachable |
| `E-IR-100` | **a value of a module compiled apart whose place in the interface is not the place the lowering gives it**, or another number of values: the program would read another value of the module | lowering | unreachable |

### `E-IR-7`

- a declaration that is applied;
- a module that is invoked on the stack without its routine;
- an access clause that invokes for the run outside the program's routine.

## The bootstrap dialect (`E-BOOT`)

The form that the neutralizer knows is `FOR id [FROM u] [BY u] TO u DO body OD`, directly under a declarer.
[Bootstrap](bootstrap.md) has the dialect.

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-BOOT-1` | **a text that the neutralizer cannot write in the dialect GNU Algol 68 compiles**: a `DPAR FOR` that is not directly under a declarer, or not of [the form it knows](#the-bootstrap-dialect-e-boot) | neutralizer | `tests/boot/refused/dpar_for.a68` |

## The runtime's own diagnostics (`E-RT`)

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `E-RT-1` | **a replayed run that takes another action than the one recorded** (spec/observability.md, `PA68_REPLAY`). Recording and replay are not built | never issued | — |
| `E-RT-2` | **a C function that ends the process by a signal**: a segmentation fault, a bus error, an illegal instruction, an arithmetic fault, an abort. The line names the call and the function: [what it tells and what to do](foreign.md#when-a-c-function-fails) | runtime | `tests/ffi/faults/faults.a68` |

## Warnings (`W-`)

| Code | Meaning | Said by | Shown by |
|---|---|---|---|
| `W-abandoned-failure` | **a failure kept by a future that was never awaited**, listed at the end of the run under `PA68_DIAGNOSTICS=verbose` (spec/observability.md O-3.5). Not built: such failures are dropped without a word | never issued | — |
| `W-before` | **an application that is, or may be, reached before its declaration is elaborated**: [which applications, and how they are reached](diagnostics/runs.md#w-before) | effects | `tests/run/fail_before_own.a68` |
| `W-conformity` | **a conformity clause without `OUT` that names no alternative for a constituent of its union**: for such a value it yields `SKIP` (RR 3.4.2); `OUT SKIP` says that the omission is meant | coercion | `tests/coerce/conformity.a68` |
| `W-jump` | **a jump that is the whole of what is given where a routine with parameters is required**: it is taken at once (RR 5.4.4.2): [what was hoped for](diagnostics/runs.md#w-jump) | coercion | `tests/run/jump_made.a68` |
| `W-hidden` | **a name means its nearer declaration, which hides one further out that was probably meant**: an identifier alone that is a jump to a nearer label (RR 5.4.4.1, 7.2.1.a), or a name of the library: [what to write](diagnostics/runs.md#w-hidden) | coercion | `tests/run/label_beside.a68` |
| `W-pragmat` | **a pragmat that the tools do not read** (spec/manifest.md 4.4): [those that they read](diagnostics/runs.md#w-pragmat) | coercion | `tests/run/pragmat_unknown.a68` |
| `W-scope` | **a scope condition that is broken for certain or may be** (an assignation, a yield of a routine, a call, a formula, a clause, an alternative, a task); the run checks it and fails with `F-scope` where it is | scope | `tests/scope/choice.a68` |
| `W-separator` | **a semicolon with no unit behind it**: before the closing symbol of a clause, or behind the last unit of a program without `BEGIN` and `END` (RR 3.2.1.b). It is taken as if it were not there | parser | `tests/run/separator.a68` |
| `W-stack` | **a stack pragmat that does not decide the size**: [why](diagnostics/runs.md#w-stack) | effects | `tests/mod/stack_below.a68` |
| `W-vec` | **a vector generator whose mode has no part that a device could hold** (a name, a routine, a row descriptor, a format, a file, a channel, a semaphore, a future): it is a heap generator in effect (`spec/vec.md` 3) | coercion | `tests/run/vec.a68` |

## Failures at run time (`F-`)

The code is `F-` and the failure class of spec/manifest.md section 7, with its blanks written as hyphens. Every engine
writes every class but `F-isolation`.

A check that is switched off (`--check`, [options.md](options.md#the-checks)) makes its failure the defined result that
it guards instead.

| Code | Meaning | Status | Shown by |
|---|---|---|---|
| `F-assertion` | **a call of `assert` whose condition is false**, a routine of the standard prelude (spec/observability.md O-4.3); it is always checked | 1 | `tests/run/holes_assert.a68` |
| `F-bounds` | **a subscript, a trim or a dimension outside its row, rows whose bounds differ where they must agree, a place outside the value in `ELEM`, or a row too long for `bytes pack` or `bits pack`**: [cases](diagnostics/runs.md#f-bounds) | 1 | `tests/run/fail_display_rows.a68` |
| `F-deadlock` | **every task of the program is halted at a `DOWN`, or a future awaits itself**, with no transput, future or call pending (Foundation §4.3) | 72 | `tests/run/fail_down_alone.a68` |
| `F-division-by-zero` | **a division by zero**: [cases, and which are checked](diagnostics/runs.md#f-division-by-zero) | 1 | `tests/run/fail_backbook.a68` |
| `F-event-not-mended` | **an event routine of a file yields TRUE and has not mended the condition**: [when it is told](diagnostics/runs.md#f-event-not-mended) | 1 | `tests/transput/fail_not_mended_lfe.a68` |
| `F-implementation` | **a limit or a fault of the implementation that the program met, or a callback released or called where none can be**: [cases](diagnostics/runs.md#f-implementation) | 70 | `tests/run/fail_bounds_apart.a68` |
| `F-integral-overflow` | **an integral result its size cannot hold**, under the `overflow` check; without it the result wraps | 1 | `tests/run/wrapcheck.a68` |
| `F-isolation` | **a condition that a recorded mode of dynamic isolation checks at run time** (Foundation §5.14). The mode is optional and not built | never issued | — |
| `F-loop-step` | **a `DPAR FOR` whose step is zero** (Foundation §5.6) | 1 | `tests/run/fail_loop_step.a68` |
| `F-nil-dereference` | **`NIL` where the value it would refer to is needed**: it is dereferenced, assigned to, sliced, selected from or taken apart for reading, its bounds are asked, or an operation needs its referent (`LEVEL`, a file) | 1 | `tests/run/fail_nil_slice.a68` |
| `F-real-exception` | **a real overflow or an invalid operation**, also in a part of a complex result, under the `real` check: a square root or a logarithm that does not exist. Without the check [the IEEE 754 values go on](floating.md) | 1 | `tests/run/realexc.a68` |
| `F-resource-exhaustion` | **the stack, the memory or another resource of the machine is exhausted or lost, or a row is asked for beyond the address space** (spec/manifest.md section 10): [which](diagnostics/runs.md#f-resource-exhaustion) | 71 | `tests/limits/recursion.a68` |
| `F-scope` | **a scope condition broken at run time**: [cases](diagnostics/runs.md#f-scope) | 1 | `tests/run/fail_event_value.a68` |
| `F-transput` | **a transput error** of the standard prelude: a file that is not open or not in the mood asked, a book in use, a write the system refuses, a format that is undefined | 1 | `tests/run/fail_flush_closed.a68` |
| `F-undefined-value` | **an undefined value where it is detected**: [cases](diagnostics/runs.md#f-undefined-value) | 1 | `tests/run/fail_repr.a68` |

## How this is checked

`make check-codes` (`tests/tools/codes-check.py`) holds the tables to the sources, both ways.

### Rows and sources

- Every code that a source of the compiler, the runtimes or the prelude can write is a row.
- Every row is written by a source, or is marked `never issued` or `retired`. Then no source writes it.
- The passes that a row names are those whose sources write the code.
- The statuses of the failures are those of the runtimes and of
  [the table of statuses](options.md#the-status-a-tool-ends-with).

### Rows and tests

- The test that a row names shows the code in its golden, or in the line of the Makefile that checks it.
- A row that says `unreachable` is a guard that no program reaches. No golden holds it.
- A row with a dash has a code that no golden shows.
- Every code in a golden, in a document of the repository or in a check tool is a row. Goldens are `tests/**/*.diag` and
  `tests/repl/*.out`.

### The frozen list and its digests

The titles are compared with `tests/codes.frozen`. The head of the list, which says what is promised, and every closed
block are held by a digest in the tool.

A new code is a row here and a line of the frozen list, in the change that makes it.

### Further tests

| What | Test |
|---|---|
| the hint that names a module of the library | `tests/run/fail_library_hint.a68`, `tests/run/fail_library_hint_mode.a68` |
| a stop inside a body | `tests/run/fail_stop_in_body.a68` |
| a routine text as a unit of a `DPAR` | `tests/run/dpar_text_units.a68` |
| a routine text that is called as a unit of a `DPAR` | `tests/run/dpar_called_held.a68` |
| the empty dump behind a refusal | `tests/ir/refused.a68` |
