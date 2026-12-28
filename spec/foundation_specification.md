# Foundation Specification — Parallel ALGOL-68 (“PA/68”)

## Release 1.3.1 — Revised Semantic Foundation (consolidated)

**Status:** Consolidated foundation specification. Release 1.3.1 supersedes Release 1.3 editorially only: no requirement has been added, removed, weakened or strengthened; Appendix C lists every change. Release 1.3 superseded Release 1.2. **Amendment 1 to Release 1.3.1** is normative and adds one rule: §4.3 now determines the program failure when several constituents of a Report parallel clause fail, and the precedence between a failure and `deadlock`; §0.7 and §8.8 refer to it (Appendix A, A-46). **Amendment 2 to Release 1.3.1** is normative and adds one rule: under §3.8 it is now a program failure of class `event not mended` when an event routine of RR 10.3 returns `TRUE` and the condition recurs with nothing changed, and no retry limit is allowed; the rule is a documented departure from Report-defined behavior (§0.4); §0.7, §5.11.1, §8.8, §10.3 and §10.4 refer to it (Appendix A, A-47). **Amendment 3 to Release 1.3.1** is normative and concerns routines that foreign code calls back, whose rules are in Companion F (`spec/foreign_interface.md`). It adds one rule to this document: under §4.3 a durable callback is a source of external events from its creation to its release, so that a program all of whose tasks are blocked waits while one exists and `deadlock` is not raised, and the condition is assessed again from the release of the last one; §0.7, §10.3 and §10.4 refer to it. §4.3, §8.1 and §8.8 refer to the rules that Companion F carries: a jump or a failure that would leave a callback is held until the foreign call returns (Companion F §5.6), a callback from a thread the runtime does not know is elaborated as a logical task of its own (Companion F §4.5), and a program may declare the intrinsics `callback` and `release callback` (Companion F §6) (Appendix A, A-48 to A-51; Appendix B). **Amendment 4 to Release 1.3.1** is normative and adds two rules. Under §4.10 no label definition and no completer (`EXIT`) may stand directly in the prelude or the postlude of a module (`E-SYN-54`); enclosed clauses and routine texts inside a module keep the Report’s rules, and the meaning of no complete Report-profile program text changes; §10.3 and §10.3.1 refer to it (Appendix A, A-52). Under §2.13.1 the declarer that follows `FUT`, and the parameter and result declarers of `PURE PROC`, are formal declarers in every context, as those of `PROC` are (RR 4.6.1): after `FUT` there are no bounds and no `FLEX` (`E-SYN-55`), and a mode indication is deflexed, so that `FUT STRING` is `FUT [] CHAR`; no declarer of a Report-profile program is affected; §1.6, §10.3 and §10.3.1 refer to it (Appendix A, A-53). **Amendment 5 to Release 1.3.1** is normative and adds one rule, under §9.1, for the operators of the standard prelude that the Report defines by widening an integral operand (RR 10.2.3.3.o, 10.2.3.5.a to d, 10.2.3.7.p, r, u, w, 10.2.3.11.n, o). At a size where every integer has a real of that size close to it, as RR 2.1.3.1.e assumes, the Report’s definitions apply as written, and the integer shall not enter the operation with more precision than the real mode of its size has. At a size where that does not hold, the integral operand is taken at its exact value: the arithmetic operators yield the exact result rounded once, and the comparisons compare exactly and are no real overflow. There the arithmetic is a selected alternative and the comparisons are a documented departure from Report-defined behavior (§0.4), the second of this document. The widening coercion is unchanged at every size, and no program whose integral operands are values of the real mode of their size changes meaning; §0.4, §0.7, §5.12.3, §10.3, §10.4 and §10.9 refer to it (Appendix A, A-54 and A-55). **Amendment 6 to Release 1.3.1** is normative and changes two rules. It withdraws one. §1.7 diagnosed an extended-profile unit that imports a Report-profile unit exporting an indication spelled like a reserved extension word (`E-LEX-1`), and required the module facility to offer renaming for that case. The case does not exist: a profile is selected for a program and is the profile of its particular program alone, and a module is extended-profile text in every compilation that reads it (§0.3, §4.10), so that a module which declares such a word is rejected in its own text (`E-SYN-53`) and publishes none, while a Report-profile program, which may declare one, publishes nothing and is accessed by no unit. The rule and the requirement are withdrawn, and the code `E-LEX-1` is retired and shall not be given another meaning. No complete Report-profile program text is affected; §0.3, §4.10, §6.3, §10.3 and §10.3.1 are brought into line (Appendix A, A-56). It widens the comparison of another. Under §3.8 an event is not mended when the condition recurs and the state of the file is as it was when the event routine was called, where Amendment 2 compared only what the test depends on: the book, the position, the logical end and the bounds. The state is the book with its logical end and bounds, the position, what has been written, the event routines, the terminator and the conversion key, the moods, and the format with the place reached in it; settings are compared by what they are, and reading is no change. A routine that returns `TRUE` having changed any of these is called again as the Report specifies, one that gives the file another event routine among them, so that the documented departure of §0.4 is narrower than Amendment 2 made it; a routine that changes the file at every call and never mends the condition is called without end, as in the Report. §0.4 and §10.3 refer to it (Appendix A, A-57). **Amendment 7 to Release 1.3.1** is normative and adds one rule. Under §3.8 it is a program failure of class `event not mended` when the routine for `on format end`, the default one included, returns `FALSE`, and the format that begins again comes to its end once more while the same value is waiting for a picture and the state of the file is as it was when the routine was called. The Report calls the routine at every end, so that the rule is a documented departure from Report-defined behavior (§0.4). A jump out of an event routine is named as outside the comparison for every event. §0.4, §0.7, §8.8, §10.3 and §10.4 refer to it (Appendix A, A-58). **Amendment 8 to Release 1.3.1** is normative. It adds one rule and makes three smaller changes. Under §6.3 the identifier of an eligible routine of the Standard Environment (§5.12.1; the classification of §9.3 is the complete list) is qualified by its position, as a routine text is, where a routine text in its place would be qualified (§6.2), the `PURE PROC` mode required there has the parameter modes and the result mode of the routine itself, and no derivation exists in which the identifier keeps the mode of its declaration: `sqrt` is accepted as an actual parameter where a `PURE PROC (REAL) REAL` is required, and `whole` only where a `PURE PROC (NUMBER, INT) STRING` is. This is qualification by position and no coercion, and the routines keep the modes that the Report gives them: an identifier ascribed such a routine, a routine that is not eligible and a routine of the program’s own are rejected with `E-MODE-3` as before, operands and unions are unaffected, no Report-profile program is concerned, and no program that was accepted changes its meaning; §2.13.4, §2.13.4.1, §2.13.9, §5.3.1, §5.12.1, §6.2, §9.3, §10.3 and §10.3.1 refer to it (Appendix A, A-59). Under §4.3 a failure in a constituent of a parallel clause does not wait for a call of foreign code in which a sibling is, and neither does a jump to `stop`: the program ends with that call in progress; §8.9 refers to it (Appendix A, A-60). Under §10.3.1 the codes `E-MODE-5` and `E-PURE-4` need no tests, because no program is known that reaches them; their rules and meanings are unchanged (Appendix A, A-61). Under §3.8 the moods of the file are struck from the state that is compared: an event routine that has only turned a mood of the file has changed nothing; §10.3 is brought into line (Appendix A, A-62). **Amendment 9 to Release 1.3.1** is normative. It widens the syntax of the extension in two places and settles three readings of Amendment 8. Under §5.8 the clause after `ASYNC` is any enclosed clause, where the text had a closed clause alone: a closed, a conditional, a case or a conformity clause, a display, or a `DPAR` or `DPAR FOR` clause, strong in the mode of the future’s value, so that `ASYNC IF … FI` and `ASYNC CASE … ESAC` are written without brackets of their own around them. The whole clause is the deterministic body and is elaborated in the task, the enquiry clause of a choice clause included; a loop clause and a parallel clause are void and stay rejected by the rules that stood, and no check is added. No program that was accepted changes its meaning; §1.6, §5.3, §5.3.4, §10.3 and §10.3.1 refer to it (Appendix A, A-63). Under §1.6 the brackets of `DPAR` are a pack of the Report and may be written `BEGIN` and `END`, as those of a collateral clause and of `PAR` may; the brackets after `PURE PROC` are those of `PROC` and have no bold form; §10.3 refers to it (Appendix A, A-64). Under §6.2 and §6.3 a unit that is rowed stands in a strong position of the mode of the elements, because what is rowed is a strong coercee (RR 6.6.1.a): in `[] PURE PROC (REAL) REAL fs = sqrt` the identifier is qualified by its position, and a routine text there is a pure routine text; §2.13.4 and §10.3 refer to it (Appendix A, A-65). Under §2.13.4.1 a routine text is treated as the identifier of a standard routine is: a derivation that qualifies it by its position is admitted only where none exists in which it stands as the unqualified routine text that it is elsewhere, so that an operator which fits without the qualification is the one identified, in whatever range it is declared; §2.13.4, §6.2, §6.3 and §10.3 refer to it (Appendix A, A-66). Under §2.13.4.1 the operator of a formula is one that needs the fewest operands qualified, and where one operator needs the first operand qualified and another the second, neither is admitted and the formula is rejected with `E-MODE-5`. A program therefore reaches that code, and under §10.3.1 it has its positive and its negative test as every code has, where Amendment 8 required none; `E-PURE-4` needs none as before; §10.3 refers to it (Appendix A, A-67). No Report-profile program is concerned by any of the five.

Release 1.3 keeps the three-way separation introduced in Release 1.1:

1. faithful implementation of the Revised Report on ALGOL 68;
2. implementation parallelism that preserves Report semantics;
3. explicit extensions with independently specified deterministic semantics.

It adds what Release 1.1 left open: a memory model for Report concurrency (§4.4), termination and deadlock rules (§4.3), Report program structure (§4.9), integration of the qualified modes `PURE PROC` and `FUT` into the mode system (§2.13), capture rules and an explicit snapshot operation (§5.3), a conservative-checking principle (§0.6, §5.0), the deterministic primitive set and floating-point policy (§5.12), a definition of failure outcomes, propagation and cancellation (§5.11, §8.6, §8.8), worked examples throughout §5, and an extended catalogue of removed constructs (Appendix A).

### Reading conventions

* “RR” denotes the Revised Report in the edition pinned by §0.2. RR section numbers refer to that edition; the traceability matrix (§10.2) is authoritative for exact clause mapping.
* Code uses UPPER stropping. Extension bold words are written in upper case like Report bold words.
* **[EXT]** marks extended-profile material.
* Identifiers of the form `E-…` are normative diagnostic codes for static checks. Message wording is not normative.

---

## 0. Purpose, authority, and compatibility

### 0.1 Purpose

PA/68 is a new implementation of ALGOL 68 with:

* complete Revised Report language support;
* shared compiler infrastructure for interpreted/reference, ahead-of-time, and JIT execution;
* concurrent execution wherever the language permits it;
* deterministic, isolated parallel computation as an extension;
* precise garbage collection and explicit runtime representations;
* testable correspondence between source semantics and generated code.

The implementation shall not obtain parallelism by weakening the meaning of Report-defined programs.

### 0.2 Normative baseline

The base language is the *Revised Report on the Algorithmic Language ALGOL 68* (van Wijngaarden, Mailloux, Peck, Koster, Sintzoff, Lindsey, Meertens, Fisker), in the edition issued as a Supplement to ALGOL Bulletin 47, which incorporates all errata authorised by the ALGOL 68 Support Subcommittee of IFIP WG 2.1 up to the end of 1978. The Computer History Museum ALGOL archive holds this edition.

The project shall maintain a **baseline manifest** identifying:

* the Report text used and any additional errata adopted after 1978, individually listed;
* every implementation-defined choice the Report leaves open (lengths and precisions, character set, stropping regime, representations, undefined-situation policies);
* the **selected alternatives** (§0.4);
* the inseparability width and memory-model mode (§4.4);
* the floating-point policy (§5.12);
* resource limits (§8.7);
* dependencies on operating system and external devices.

Where this document summarizes Report semantics, the Report remains authoritative. A summary shall not be used to override a Report requirement.

### 0.3 Language profiles

**Report profile.** Implements the base language without reserving additional bold words or changing the meaning of existing constructs. Pragmats and command-line options may select implementation facilities but shall not silently change source-language semantics.

**Extended profile [EXT].** Adds the facilities marked **[EXT]**. A profile is selected for a program and is the profile of its particular program (RR 10.1.1) alone; the selection shall be recorded in compilation artifacts. A module (§4.10) has no profile of its own to declare: it is extended-profile text in every compilation that reads it, whatever profile is selected for the program. The compatibility promise applies to Report-profile programs. Extension-enabled source has additional lexical and static-semantic restrictions (§1.7).

### 0.4 Compatibility obligation and selected alternatives

For a Report-defined execution, PA/68 shall produce behavior permitted by the Report, subject to the baseline manifest and the supplied external inputs.

Where the Report permits alternative elaboration orders or outcomes, PA/68 may select among them. Such selection shall not introduce an otherwise impossible result or failure, duplicate or suppress an external effect, or replace required concurrent progress with an invalid sequential execution.

**Selected alternatives.** Every Report-permitted alternative that PA/68 resolves in an observable way (for example the elaboration order of ordinary collateral constituents, §4.1) shall be documented in the manifest as a *selected alternative*. **Selection stability:** a documented selection is part of the compatibility contract; changing it is a compatibility-affecting change and requires a manifest version increment. Without this rule, §0.5(3) would be unenforceable. The arithmetic of §9.1 with an integral operand, at a size where widening is not total, is a selected alternative.

**Documented departures for transput events.** §3.8 departs from the compatibility obligation in two situations. When an event routine of RR 10.3 returns `TRUE` and the condition recurs with the state of the file unchanged, the Report calls the routine again. When the routine for `on format end` returns `FALSE` and the format that begins again comes to its end for the same value with the state of the file unchanged, the Report calls the routine again as well. In both PA/68 ends the program with a failure instead. The departures are deliberate, are recorded in the manifest (§0.7), and are confined to those situations.

**Documented departure for comparisons with an integer.** §9.1 departs from the compatibility obligation in a further situation: at a size where widening is not total, a comparison of a real or a complex number with an integer of that size yields the relation with the integer’s exact value, where the Report compares with the integer widened (RR 10.2.3.5.c, d, 10.2.3.7.u, w). The two differ only where the integer is not a value of the real mode of its size and the other operand is the real nearest to it. The departure is deliberate, is recorded in the manifest (§0.7), and is confined to those sizes; where widening is total the Report’s comparison stands.

Programs whose behavior is undefined by the Report acquire no compatibility guarantee merely because PA/68 accepts their syntax (see §0.7).

### 0.5 Determinism obligation

PA/68 does **not** claim that every Report program has a single deterministic result. Its guarantees are:

1. a program with uniquely determined Report behavior retains that behavior under different worker counts and schedules;
2. eligible deterministic extensions have the semantics specified in §5;
3. implementation parallelism introduces no additional observable nondeterminism.

Determinism is relative to the same external inputs and implementation parameters. External events are not made deterministic by the scheduler.

### 0.6 Conservative checking principle

Wherever PA/68 must *prove* a property in order to accept a program under an extension (§5), to apply a transformation (§6.5), or to eliminate a check (§3.4), the following holds:

* **unprovable ⇒ not assumed.** For extension eligibility, the program is rejected with a diagnostic naming the rule and the construct (§5.0). For transformations, the untransformed correct strategy is retained.
* **never silent miscompilation.** No option, heuristic, or confidence threshold may substitute for proof.
* **dynamic checking is optional and explicit.** An implementation may offer documented runtime checks that accept otherwise-rejected programs (§5.14); their use is recorded in artifacts.

### 0.7 Report-undefined situations

The manifest shall contain a section listing each Report-undefined situation the implementation recognises and PA/68’s policy for it, at minimum: scope violation detected dynamically, bounds violation, integral overflow, real overflow and invalid operation, division by zero, dereferencing `NIL`, use of an undefined value where detected, a parallel clause all of whose constituents are halted (§4.3), and resource exhaustion. Each policy names a failure class (§8.8). Where such situations arise in several constituents of parallel clauses, §4.3 determines which single failure is reported and how it relates to `deadlock`. The entry for halted constituents names the sources of external events that keep that situation from being a `deadlock`, a durable callback among them (§4.3). Programs reaching such situations are category 4 or 5 in §10.4. The same section of the manifest records the policies of §3.8 for a transput event that is reported as mended and is not, and for a format that begins again and comes to its end with nothing changed, with their failure class. The Report leaves only one of these situations undefined, `on format end` after `TRUE`; for the others the entry is a documented departure (§0.4) and not a policy for an undefined situation. Programs reaching any of them are category 4. The same section states for each size whether widening is total (§9.1). For the sizes at which it is not, it records the policy of §9.1 for an integral operand that has no real of its size close to it, a situation that the Report’s assumption excludes (RR 2.1.3.1.e): the operators of §9.1 take such an operand at its exact value, and its widening in any other position is a real overflow. Beside that policy it records what §9.1 selects and where §9.1 departs for an integral operand that has a close real and does not equal it (§0.4). Programs whose yields depend on any of these are category 4.

### 0.8 Normative terms

**shall** — required; **shall not** — prohibited; **may** — permitted; **should** — recommended. A facility described as a future direction is not a conformance requirement.

---

## 1. Source language and parsing

### 1.1 Lexical structure

The Report profile shall recognise the Report’s lexical conventions: bold words, the stropping regimes of RR 9.4 (UPPER, POINT, RES; the manifest states which are supported), identifiers and mode indications, denotations, special symbols, comments, format texts, and pragmats.

Report comment forms retain their paired delimiters; `# … #` shall not be reinterpreted as an end-of-line comment. Additional comment conventions belong to the extended profile.

### 1.2 Existing parallel syntax

`PAR` is a Report facility (RR 3.3), not a PA/68 extension. The implementation shall support parallel clauses and the synchronization operations of RR 10.2.4. Their syntax and semantics are not replaced by §5.

### 1.3 Format recognition

Lexer and parser shall jointly recognise format texts (RR 10.3.4). A format may be tokenised as one intermediate object only if that object retains everything needed to parse and elaborate pictures, embedded units, runtime-dependent components (replicators, dynamic insertions), lexical environment, and source positions. A format shall not be reduced to a string of literal directives.

### 1.4 Parsing architecture

The production compiler may use a conventional parser followed by identification and mode analysis, relying on the Report’s mode-independent parsing property (RR 0.1.4.2). Identification, mode analysis, operator identification and coercion insertion are mutually dependent in ALGOL 68 (applied occurrences may precede defining occurrences within a range; operator identification requires operand modes); the pipeline of §7.1 describes responsibilities, not a strict single pass.

The internal syntax representation shall retain enough information to implement declaration relationships, identification rules, contextual coercions, clause distinctions, and balancing.

### 1.5 Two-level grammar reference component

The project should maintain a machine-readable transcription of relevant Report productions with links from compiler rules and tests to their normative sources. A two-level grammar recogniser may be developed as research and validation infrastructure. It shall not be declared a complete normative oracle without a documented account of substitution and consistency constraints, recursive dependencies, termination, ambiguity handling, and correspondence with identification and mode rules. Recursive prediction without terminal consumption is not, by itself, a syntax error. Agreement of two parsers on a finite corpus is evidence of consistency, not proof of equivalence.

### 1.6 Extension syntax **[EXT]**

```text
deterministic-clause ::= DPAR "(" strong-unit "," strong-unit { "," strong-unit } ")"
deterministic-loop   ::= DPAR FOR identifier [ FROM meek-int-unit ] [ BY meek-int-unit ]
                                 TO meek-int-unit DO strong-serial-clause OD
future-clause        ::= ASYNC strong-enclosed-clause
await-formula        ::= AWAIT operand                 -- monadic operator, §5.9
snapshot-formula     ::= SNAPSHOT operand              -- monadic operator, §5.3
qualified-proc-mode  ::= PURE PROC [ "(" mode { "," mode } ")" ] ( mode | VOID )
future-mode          ::= FUT mode
qualified-op-decl    ::= PURE OP operator "=" routine-text  -- and the PURE PROC forms of
                                                          -- identity declarations, §6.2
```

These productions are schematic; the implementation integrates them with the Report’s unit, mode and contextual rules (§2.13, §5). Note:

* `DPAR` uses the Report’s collateral separator, the comma. The semicolon form of Release 1.1 is withdrawn (Appendix A-24).
* The round brackets of `DPAR` are those of a collateral clause: a pack of the Report (RR 1.3.3.d, 3.1.1.B), which is written in the brief style with `(` and `)` or in the bold style with `BEGIN` and `END`, the two of one clause in the same style. `DPAR BEGIN u1, u2 END` is `DPAR (u1, u2)`, as `PAR BEGIN u1, u2 END` is `PAR (u1, u2)` in the Report (RR 3.3.1.c). The brackets after `PURE PROC` are another matter: they are those of `PROC`, which the Report writes in the brief style alone (RR 4.6.1.p), and `BEGIN` and `END` do not stand for them.
* `DPAR`, `ASYNC`, and `DPAR FOR` occur in **strong positions only**, like displays (§2.8); `DPAR` has at least two units.
* The clause after `ASYNC` is an enclosed clause, in the brief or in the bold style: one of the Report’s (RR 1.2.2.A), which are the closed, collateral, parallel, conditional, case, conformity and loop clauses, or a `DPAR` or `DPAR FOR` clause. §5.8 says what each of them is in that position, and which of them no future admits.
* `AWAIT` and `SNAPSHOT` are monadic operators of the extension environment, identified for whole families of modes (§2.13.5).
* The declarer that follows `FUT`, and the parameter and result declarers of `PURE PROC`, are formal declarers in every context (§2.13.1).
* There is no `seq` (Appendix A-23) and no `atomic`.

“strong positions only” refers to the construct’s local grammatical position, including strong alternatives supplied by balancing.

### 1.7 Reserved words and collisions **[EXT]**

In the extended profile the bold words `DPAR`, `ASYNC`, `AWAIT`, `SNAPSHOT`, `FUT`, `PURE` and `VEC` (Companion V, `spec/vec.md`, decision D87) are reserved and may not be declared as mode indications, operators or priorities (`E-SYN-53`). A Report-profile program may use them freely. Collisions shall never be resolved silently: a text that declares one of these words is rejected wherever they are reserved, and never reinterpreted.

**No collision on import.** No indication spelled like one of these words reaches extended-profile text from another unit. A module is extended-profile text in every compilation that reads it (§0.3, §4.10), so a module that declares such a word is rejected with `E-SYN-53` in its own text, whether it is compiled for itself or with a program that accesses it, and no module publishes one. A Report-profile program may declare them, but it is a particular program: it publishes nothing, and no unit accesses it. An extended-profile unit that imports a Report-profile unit exporting a colliding indication, the case that this section diagnosed with `E-LEX-1` before Amendment 6, therefore does not exist, and this document requires no renaming of the module facility on its account. Whether the facility offers renaming for purposes of its own is that facility’s matter (companion document M). The code `E-LEX-1` is retired (§10.3.1; Appendix A, A-56).

---

## 2. Modes, names, coercions, and scopes

### 2.1 Modes

The implementation shall support the complete Report mode system and the modes of the Standard Environment: references, routines, structures, unions, rows of any dimensionality, flexibility, recursive mode declarations, the `LONG`/`SHORT` families, and the transput and synchronization modes. A short list of primitive modes is not an exhaustive language definition.

### 2.2 Bounds, flexibility, and transient names

Row bounds are runtime properties of multiple values and their descriptors (RR 2.1.3.4). They are not static type parameters: `[] INT values = (1, 2, 3)` uses an ordinary row mode, and formal parameters involving rows follow Report mode and coercion rules without a bounds-unification type system.

Flexibility is a **static** property of modes of names (`REF FLEX …`, RR 4.6) governed by the Report’s deflexing rules; the mode of a value is never flexible. The dynamic operations are bounds checks and bounds changes.

The Report constrains names referring to elements or subvalues of flexible multiple values as **transient names** (RR 2.1.3.2 with the slice and selection rules of RR 5.3): such a name may be used as the destination of an assignation or be dereferenced, but may not be ascribed, assigned as a value, or otherwise retained. The compiler shall enforce these restrictions statically. Transient names are the Report’s own mechanism for making flexible-row reshaping safe; §3.3 and §8.5 rely on it.

### 2.3 Recursive modes and equivalence

Modes may be represented as finite, possibly cyclic graphs. The compiler shall implement RR 7.3 (equivalence) and RR 7.4 (well-formedness) and the union restrictions of RR 4.7. Hash-consing, graph algorithms and coinductive comparison may implement these rules.

A declaration identifier shall not create a nominal distinction where the Report requires equivalence. No “every cycle passes through `REF` or `PROC`” shortcut shall replace RR 7.4. Required traceability tests include:

```algol68
MODE A = REF A;                        # ill-formed (RR 7.4) #
MODE P = PROC P;                       # ill-formed (RR 7.4) #
MODE L = STRUCT (INT v, REF L next);   # well-formed #
MODE Q = PROC (REF Q) REF Q;           # well-formed, although every cycle passes only through REF and PROC #
```

### 2.4 Values and names

The implementation shall distinguish values from names in all semantic stages. RR 4.4 defines the variable declaration `INT x := e` as the identity declaration `REF INT x = LOC INT := e`: the identifier is ascribed a *name* yielded by a generator, and the location is that name’s referent. What must be preserved is therefore name identity, the naming of components and elements (selection and slicing yield names where RR 5.3 says so), generator semantics, and aliasing through any number of `REF` layers—not an invented “variable” concept. The annotated syntax tree and IR shall make these distinctions explicit.

### 2.5 Coercions and hips

The compiler shall implement the Report’s coercions (RR 6): deproceduring, dereferencing, uniting, widening, rowing, voiding. There is no coercion from `REF T` to a mode `HEAP T`; `HEAP` is a generator token, not a mode constructor.

Jumps, skips and nihils are **hips** (RR 5.4.4, 5.5.2, 5.2.4): they are admitted in strong positions only and take the mode required by the context *syntactically*. The 1968 Report’s hipping and proceduring coercions were removed by the Revision and shall not be reintroduced.

### 2.6 Coercion contexts and balancing

Soft, weak, meek, firm and strong positions retain their RR 6.1 meanings. Actual parameters, routine results, and the units governed by a cast’s required mode are strong positions. Operands of formulas are firm positions. The enquiries of conditional clauses retain their Report contexts; in particular, a conditional’s Boolean enquiry is meek.

A coercion’s permitted strength applies to the **local occurrence at which the coercion is inserted**, not to every enclosing construct.

**Balancing.** The compiler shall implement the Report’s balancing rules for serial and choice clauses, including completers and the mode relationships required by the applicable productions.

A balanced clause in a non-strong position shall not be checked merely by imposing an externally desired mode strongly on all its yielding alternatives. Where the Report’s balancing production provides a determining yield, that yield shall justify the balanced mode at the enclosing strength; the remaining yields are checked in the strong positions provided by that production, subject to its mode-relationship conditions.

Thus, for a balanced clause used as an operand:

* the enclosing position is firm;
* the determining yield must be admissible at firm strength;
* another alternative may contain a strong coercion where balancing supplies a strong position.

“Determining yield” concerns determination of the clause’s **result mode**. It does not refer to the conditional’s Boolean enquiry and does not imply that the determining alternative is evaluated first.

The same distinction applies to extension constructs and coercions described as strong-only. A strong position within a balanced clause remains strong even when that clause occurs within a non-strong construct.

### 2.7 Coercion resolution

Coercion insertion shall be based on explicit semantic judgments covering source mode, contextual requirement, permitted coercions, identification and balancing, and resulting mode. A greedy “first applicable step” algorithm shall not be assumed complete. Inserted coercions appear explicitly in the annotated tree and typed IR. Diagnostics should identify the contextual requirement and the failed rule.

The compiler’s coercion judgments shall include the applicable balancing derivation.

An implementation may organize resolution as follows:

1. Determine the enclosing coercion strength and any contextually required mode.
2. Enumerate the determining yields and modes permitted by the applicable Report balancing production.
3. Check each determining yield at the enclosing strength.
4. Check the other yielding positions at the strengths prescribed by that production, applying its mode relationships.
5. Apply extension coercions only at occurrences whose local strength permits them.
6. Retain the derivation selected by the Report rules and the explicit extension disambiguation rules.

This is an implementation strategy for the normative judgments, not permission to replace Report balancing with unrestricted common-mode inference.

A candidate shall not become valid merely because a desired operator signature would make all the alternatives match if they were treated as strong.



### 2.8 Collateral displays

Row displays, structure displays and vacuums (RR 3.3.1) occur only in strong positions whose required mode is a row or structure mode, and a display has at least two units; a one-element row arises from rowing a single unit (RR 6.6). The required mode, never an equal-mode/unequal-mode heuristic, determines the construction:

```algol68
MODE PAIR = STRUCT (INT left, INT right);
PAIR p = (1, 2);           # structure display #
[] INT r = (1, 2);         # row display #
[] INT e = ();             # vacuum #
```

### 2.9 Locations and elaboration

Generators and variable declarations create locations according to RR 5.2.3 and 4.4. Repeated elaboration creates distinct locations; the runtime model distinguishes activations of recursive routines, loop bodies, nested clauses and concurrently elaborated clauses. An identity declaration does not, by itself, create an assignable location.

### 2.10 Scope conditions

The implementation shall enforce the Report’s scope requirements (RR 2.1.1.3, 5.2.1.2 for assignations, 4.4 for ascription) using static scope and escape analysis, activation-specific lifetimes, runtime scope descriptors, and dynamic checks where static proof is insufficient. Three requirements are explicit:

1. The scope of a routine is determined by its *necessary environ* (RR 5.4.1.2 with the “necessary for” relation of RR 3.2.2), which is more permissive than the environ of elaboration. Implementations using the latter reject Report-legal programs and are non-conforming.
2. With `PAR`, activations form a tree. Scope comparison between names created in sibling branches shall use environ identity and ancestry, not a depth counter.
3. Failure to prove a scope condition statically shall not, by itself, reject a Report-legal program.

A static-only sublanguage profile, in the tradition of ALGOL 68S, may be offered separately; it is not the Report profile.

### 2.11 Allocation is not scope permission

Physical allocation and semantic scope are distinct. Moving an environment to the heap does not authorise an escape the Report forbids. Conversely, storage may be retained beyond its semantic lifetime for safety, provided forbidden operations do not become observably valid.

### 2.12 Closures

Routine values preserve the required lexical environment and scope behavior. Static links, flat captured environments, shared environment objects or equivalents may be used. Recursion, mutually dependent declarations and captured names are elaborated according to the Report, not a special-case closure rule. §6.2 as the additional frozen-environment rule applies for qualified routine texts only.

### 2.13 Qualified modes in the mode system **[EXT]**

The extended profile adds two mode constructors: `PURE PROC …` (a routine satisfying the §6.2 contract) and `FUT M` (a future of a shareable mode, §5.8). This subsection fixes their place in the Report’s mode system. Nothing here changes the modes, coercions or identification of Report-profile programs, which contain neither constructor.

#### 2.13.1 Spelling and equivalence

The qualifier is part of the mode: `PURE PROC (INT) INT` and `PROC (INT) INT` are distinct, non-equivalent modes; `FUT INT` is distinct from `INT`. RR 7.3 equivalence extends structurally: two `PURE PROC` modes are equivalent iff their parameter and result modes are pairwise equivalent; two `FUT` modes are equivalent iff their component modes are. Hash-consing treats the qualifier as a constructor tag.

**Declarers of the qualified modes.** The Report has virtual, actual and formal declarers (RR 4.6.1.A, B), and its declarators for `REF`, `PROC` and `UNION` fix the kind of the declarers they contain, whatever the kind of the declarer in which they stand (RR 4.6.1.c, o to r, s to u). The declarators of the qualified modes do the same:

- the declarer that follows `FUT` is a **formal** declarer;
- the parameter declarers and the result declarer of `PURE PROC` are formal declarers, as those of `PROC` are (RR 4.6.1.o, p, r); `PURE` changes nothing in them.

Both hold wherever the declarator stands: in a formal declarer (as in an identity declaration, a formal parameter or a cast), in the virtual declarer that follows `REF`, and in an actual declarer (as in a generator, a variable declaration or a mode declaration).

**What follows for `FUT`.** A formal declarer has no bounds (RR 4.6.1.l) and no `FLEX` of its own (RR 4.6.1.g admits `FLEX` in a virtual and in an actual declarer only), a mode indication that stands as a formal declarer specifies the deflexed mode (RR 4.6.1.b, 4.7.1), and only an actual declarer is elaborated (RR 4.6.2). Therefore:

1. **Bounds.** The declarer after `FUT` contains no bounds. `FUT [] INT` is the declarer in every context, a generator and a variable declaration included; `FUT [1 : n] INT` is not a declarer.
2. **`FLEX`.** `FLEX` stands in the declarer after `FUT` only in the virtual declarer that follows a `REF`; as the mode shall be shareable (§2.13.2), such a `REF` occurs only in the signature of a `PURE PROC`. `FUT FLEX [] INT` is not a declarer.
3. **Mode indications.** `FUT STRING` specifies the same mode as `FUT [] CHAR`, and after `MODE V = [1 : n] INT`, `FUT V` specifies the same mode as `FUT [] INT`.
4. **Elaboration.** The declarer after `FUT` is never elaborated: the bounds in the declaration of `V` are not elaborated on account of `FUT V`. An actual declarer `FUT M` supplies the completed future of §2.13.6 and needs no bounds, since the bounds of a row that a future holds are those of the value its computation yields (§5.8).

Where `FUT` is the innermost declarator that fixes the kind of a declarer, bounds or `FLEX` in that declarer are rejected with `E-SYN-55`. Where a `REF`, a `PROC`, a `PURE PROC` or a `UNION` inside the declarer after `FUT` is the innermost, the declarer is checked as it is without `FUT`, and a fault is diagnosed as it is there. The declarers of a `PURE PROC` are likewise checked and diagnosed as those of a `PROC` are.

```algol68
MODE V = [1 : n] INT;
FUT [] INT f = ASYNC (squares (n));       # correct #
FUT V g = f;                              # the same mode; n is not elaborated on account of FUT V #
FUT [] INT fv;                            # correct in a variable declaration; fv refers to a completed future, §2.13.6 #
REF FUT [] INT r = HEAP FUT [] INT;       # correct in a generator #
FUT [1 : n] INT h;                        # E-SYN-55: bounds after FUT #
FUT STRUCT ([1 : 3] REAL v, BOOL b) i;    # E-SYN-55: bounds after FUT #
FUT FLEX [] INT k;                        # E-SYN-55: FLEX after FUT #
FUT STRING s = ASYNC (render (p));        # the mode FUT [] CHAR #
FUT [] CHAR t = s;                        # correct: the same mode #
PURE PROC (STRING) STRING twice = (STRING x) STRING: x + x;   # the mode PURE PROC ([] CHAR) [] CHAR #
```

**Deflexing.** For RR 4.7.1 a `FUT` mode and a `PURE PROC` mode are treated as the non-stowed modes of rule a are: each deflexes to itself. Since the mode after `FUT` is always specified by a formal declarer, no mode `FUT M` has an `M` that is flexible or that contains a flexible mode other than behind a `REF`. `ASYNC` (§5.8) and `AWAIT` (§5.9) therefore need no deflexing rule, and the equivalence above compares component modes that are deflexed already. In a recursive mode the deflexed mode is determined on the mode graph (§2.3), as it is for the result of a `PROC`: after `MODE T = STRUCT (STRING s, FUT T rest)` the mode that follows `FUT` is the mode `D` for which `D` is `STRUCT ([] CHAR s, FUT D rest)`.

**Why formal and not virtual.** A future is like a name in one respect: its handle has a finite representation that does not contain the value, which is why `FUT` shields recursion as `REF` does (§2.13.2). A virtual declarer, as after `REF`, would keep bounds out as well. But a virtual declarer may be flexible, and a mode indication in it keeps its flexibility (RR 4.6.1.a, g), because flexibility is a property of names (§2.2). A future holds a value, and the mode of a value is never flexible (§2.2, RR 4.7). With a virtual declarer `FUT FLEX [] INT` would be a mode distinct from `FUT [] INT` with nothing to tell their values apart; `FUT STRING` and `FUT [] CHAR` would be two modes with no coercion between them (§2.13.4), although §5.2 takes `STRING` as the value mode `[] CHAR`; and `AWAIT` would have to deflex what it yields, as dereferencing does (RR 6.2.1.a). The Report uses formal declarers where a declarator describes values that are handed over and not a location: for the parameters and the result of `PROC` and for the constituents of `UNION`. `FUT` is of that kind.

**Relation to the Report.** The Report defines neither constructor, so the rule places two declarators of the extension in the Report’s own distinction and departs from nothing: it is neither a selected alternative nor a documented departure under §0.4. No declarer of a Report-profile program is affected.

#### 2.13.2 Well-formedness

For RR 7.4, `FUT` and `PURE PROC` shield recursion as `REF` and `PROC` do (a future handle and a routine value have finite representation), with the analogous exclusions:

```algol68
MODE F = FUT F;                         # ill-formed: E-MODE-2 (awaiting would yield F again) #
MODE G = PURE PROC G;                    # ill-formed: E-MODE-2 #
MODE T = STRUCT (INT v, FUT T rest);     # well-formed #
```

`FUT M` additionally requires `M` to be shareable (§5.2); otherwise `E-MODE-1`. `FUT VOID` is prohibited (`E-EFF-8`).

#### 2.13.3 Placement

Qualified modes may appear as components of structures, element modes of rows, constituents of unions, referents of `REF` (so variables of qualified mode exist), and parameter or result modes of routines, qualified or not. `REF FUT M` and `REF PURE PROC …` are names and therefore not shareable; they are ordinary Report-style names otherwise.

#### 2.13.4 Coercions

|Coercion|Applies to|Positions|Rule|
|-|-|-|-|
|deproceduring|`PURE PROC R` (no parameters)|all positions where RR 6.3 admits deproceduring|calls the routine, yielding `R`; identical to the unqualified case|
|dereferencing|`REF FUT M`, `REF PURE PROC …`|as RR 6.2|ordinary|
|**relaxing**|`PURE PROC P R` → `PROC P R`|**strong positions only**|a single relaxing step, placed after any dereferencing and before any uniting, rowing or voiding|
|uniting|`PURE PROC …`, `FUT M` into a union containing that exact mode|as RR 6.4|ordinary|
|rowing, voiding|any|as RR 6.6, 6.7|ordinary|
|any coercion *into* `PURE PROC`|—|none|a routine value never acquires `PURE` by coercion; see §6.3 for qualification of routine texts and of the identifiers of eligible standard routines, which is qualification by position and no coercion|
|any coercion *out of* `FUT M`|—|none|awaiting is explicit (§5.9); there is no implicit awaiting coercion|

Relaxing is strong-only so that operator identification, firm relatedness and balancing in firm positions are untouched. In a strong position, `PURE PROC (REAL) REAL g` may be passed to a parameter of mode `PROC (REAL) REAL`, assigned to a `REF PROC (REAL) REAL`, or ascribed by `PROC (REAL) REAL k = g`.

**Relaxing**

A value of mode `PURE PROC P R` may be relaxed to `PROC P R` in a **local strong position only**. The parameter and result modes are unchanged.

Relaxing:

* is not subtyping;
* is not admitted as a firm coercion;
* does not qualify an unqualified routine value;
* does not change the routine’s code, captured values, necessary environment, semantic scope, or initialization state;
* may occur in a strong yielding alternative supplied by a Report balancing production, even when the enclosing clause is non-strong.

**Qualification by position**

A routine text that stands in a local strong position of a `PURE PROC` mode is a pure routine text and yields a value of that mode (§6.2). The identifier of an eligible standard routine does the same under the conditions of §6.3. Neither is a coercion: no step leads from an unqualified routine mode to a qualified one, and a value of an unqualified routine mode stays unqualified wherever it goes. In every position that does not qualify it, the identifier of a standard routine has the mode of its declaration, so that operator identification, firm relatedness, balancing in firm positions and uniting are untouched. A unit that is rowed stands in a strong position of the mode of the elements (§6.2). Where the position is one that the balancing of a clause supplies, and that clause is not itself in a strong position, §2.13.4.1 says when it qualifies.

##### 2.13.4.1 Preference over derivations involving relaxing

For a strong occurrence with a required mode, the compiler shall first determine whether a complete permitted derivation exists **without relaxing**. If one exists, it takes precedence over a derivation requiring relaxing.

Only when no such derivation exists may the compiler use relaxing, at the place permitted by the coercion rules. This is a normative preference between complete derivations, not a greedy “first applicable coercion” algorithm.

In particular, direct uniting into a constituent equivalent to the qualified routine mode takes precedence over relaxing followed by uniting into an unqualified constituent.

```algol68
PURE PROC (INT) INT p = (INT x) INT: x;

UNION (PURE PROC (INT) INT, PROC (INT) INT) u = p;
# u contains the PURE PROC constituent #
```

To select the unqualified constituent, the programmer may make the relaxation explicit through an intermediate ascription:

```algol68
PROC (INT) INT q = p;
UNION (PURE PROC (INT) INT, PROC (INT) INT) v = q;
# v contains the PROC constituent #
```

**Derivations that qualify by position.** Two kinds of unit are qualified by their position: a routine text (§6.2) and the identifier of an eligible standard routine (§6.3). A derivation that does not qualify such a unit takes it **as it stands**: the identifier in the mode of its declaration, and the routine text as the unqualified routine text that it is in every other position. A derivation that qualifies such a unit by its position is admitted only where no complete permitted derivation exists in which that unit is taken as it stands. This is determined before the preference above, which then applies among the derivations admitted: a derivation that takes every unit as it stands and relaxes comes before one that qualifies a unit and does not relax. Uniting raises no such question: a position that requires a union qualifies neither a routine text nor an identifier (§6.3), so that `sqrt` is united into a union with both a qualified and an unqualified constituent as the `PROC (REAL) REAL` that it is.

Where the context fixes the required mode, a unit as it stands has no derivation into a `PURE PROC` mode, and the question does not arise (§6.3). It arises where the alternatives of a balanced clause determine the mode, in a position that is not strong (§2.6), and so above all for an operand: one alternative may supply a `PURE PROC` mode as the determining yield while a routine text or such an identifier stands in a strong position that balancing supplies. An operand is **qualified** when a unit of it is qualified by its position. The operator of a formula is identified in three steps:

1. **Every operand as it stands.** The operator is identified by the Report’s rules with every unit of the operands taken as it stands. If there is such an operator, in whatever range it is declared, it is the operator of the formula, and no operand is qualified. A routine text in an operand is then an ordinary routine text, and its body is not held to the contract of §6.2.
2. **One operand qualified.** Only where there is none is an operator admitted that needs one operand qualified; the other operand of a dyadic formula is taken as it stands.
3. **Both operands qualified.** Only where there is none of these either is an operator admitted that needs both operands qualified.

Within each step the Report’s identification decides, the nearer range first (RR 7.2.1.a), save in the case that follows. An operator that this identification does not reach, because a nearer range declares one of which it is not independent, is a candidate in none of the steps.

**Two operators that qualify different operands.** In the second step one operator may need the first operand qualified and another the second. Each takes as it stands the operand that the other needs qualified, so that by the rule above neither qualification is admitted, and the ranges in which the two are declared decide nothing. The formula is rejected with `E-MODE-5`, also where a further operator would take both operands qualified. A cast of one operand says which mode that operand has, and with it which operator is meant.

```algol68
MODE FN = PURE PROC (INT) INT, ANY = PROC (INT) INT;
FN g = (INT n) INT: n; INT calls := 0; PRIO WITH = 5;

BEGIN
  OP WITH = (ANY a, ANY b) INT: 1;
  BEGIN
    OP WITH = (FN a, ANY b) INT: 2, WITH = (FN a, FN b) INT: 3;
    INT i = (choose | g | (INT n) INT: (calls +:= 1; n)) WITH (choose | g | (INT n) INT: n);
    # 1: both operands as they stand; the texts supply ANY and g relaxes, and the first text is not held to purity #
    INT j = g WITH g;      # 3: no unit that a position qualifies #
    SKIP
  END
END;

BEGIN
  OP WITH = (ANY a, FN b) INT: 1;
  BEGIN
    OP WITH = (FN a, FN b) INT: 2;
    INT i = (choose | g | (INT n) INT: n) WITH (choose | g | (INT n) INT: n);   # 1: one operand qualified comes before both #
    SKIP
  END
END;

BEGIN
  OP WITH = (ANY a, FN b) INT: 1, WITH = (FN a, ANY b) INT: 2;
  INT i = (choose | g | (INT n) INT: n) WITH (choose | g | (INT n) INT: n);      # E-MODE-5: 1 needs the second operand qualified, 2 the first #
  INT j = FN (choose | g | (INT n) INT: n) WITH (choose | g | (INT n) INT: n);   # 2: the cast says that the first operand is an FN #
  INT k = g WITH (choose | g | (INT n) INT: n);                                  # 2: no tie, g is an FN as it stands #
  SKIP
END
```

The identifier of an eligible standard routine in the place of one of these routine texts is decided in the same way.

If an extension-induced ambiguity remains after the Report rules and this preference have been applied, the construct is rejected with `E-MODE-5`. Declaration order, compiler pass order and optimization settings shall not select an observable coercion outcome.

#### 2.13.5 Operator identification, firm relatedness, and balancing

Operator declarations and applied operators remain subject to RR 4.5, 4.7, 5.4.2, 7.1 and 7.2, extended only by the explicitly specified qualified modes and restrictions below.

`PURE OP` is a contract on the declared operation. It is **not an additional overload discriminator**. An ordinary and a pure operation cannot be distinguished solely by their declaration qualifier. Result modes likewise do not introduce a new basis for operator identification.

Operands are firm positions. Relaxing is not available at a direct firm occurrence. Other Report-permitted firm coercions remain available, including dereferencing, deproceduring, and uniting where the Report admits them.

Consequently:

- an operand is not implicitly awaited to satisfy an operator parameter;
- a qualified routine operand is not directly relaxed to satisfy an unqualified routine parameter;
- these prohibitions do not remove other Report-permitted firm coercions;
- a balanced operand may nevertheless contain a relaxing coercion in a **locally strong alternative**, under §2.6.

For example:

```algol68
PURE PROC (INT) INT p = (INT x) INT: x;
PROC (INT) INT q = (INT x) INT: x + 1;

OP APPLY = (PROC (INT) INT f) INT: f (10);

INT a = APPLY p;                       # rejected: no firm relaxing #
INT b = APPLY (IF choose THEN p ELSE q FI);
```

The second application is admissible when the ordinary Report rules identify `APPLY`: the `q` alternative supplies the unqualified routine mode at firm strength, and balancing supplies a strong position in which `p` can relax.

This does not license:

```algol68
INT c = APPLY (IF choose THEN p ELSE p FI);
```

Here neither alternative can supply the required unqualified mode at firm strength. Operator identification shall not manufacture a determining yield by treating both alternatives as strong.

Firm relatedness and the union restrictions shall be obtained from the Report’s mode relationships, extended with the qualified constructors and their admitted firm coercions. Relaxing is not an edge in the firm-coercion relation. In particular, parameterless deproceduring must still be considered; differing constructor tags alone do not establish that two modes may coexist in a union.

`AWAIT` and `SNAPSHOT` remain generic monadic operations of the extension environment. Their identification follows the Report rules plus their specified signatures. User declarations of either token remain prohibited.

##### 2.13.5.1 Additional reference-distinguished overload restriction **[EXT]**

The following is an **additional PA/68 restriction**, not a relaxation or replacement of Report operator-declaration legality.

Two operand modes are **reference variants for this restriction** when:

1. the Report’s applicable deflexing relationships have been accounted for;
2. removing zero or more leading `REF` constructors from each leaves equivalent shareable value modes; and
3. their numbers of leading reference layers differ.

This comparison:

- uses RR mode equivalence rather than spelling;
- includes names of flexible rows where the Report’s deflexing rules apply;
- does not erase references inside structures, row elements, unions, or routine signatures;
- does not erase `PURE` or `FUT`;
- does not equate modes merely because both can deprocedure to another mode.

Two operator declarations are **reference-distinguished** when they have the same token and arity and their operand tuples:

- are equivalent at every unchanged position;
- differ only by the reference-variant relationship at the changed positions; and
- have at least one changed position.

Result modes do not affect this test.

Examples of signature pairs covered by the restriction are:

```text
([] INT) INT                 versus (REF [] INT) INT
(REF [] INT, INT) INT        versus ([] INT, INT) INT
(REF REF M, BOOL) M          versus (REF M, BOOL) M
```

The last example requires `M` to be shareable.

**Effective declarations.** The check shall include declarations that the Report’s identification rules could select at the site for the relevant reference variants. An outer declaration shall not be omitted merely because a nearer declaration is applicable to one variant but not another. Declarations that are inaccessible under the Report’s identification rules are not made visible by this restriction.

The check is performed:

- when a `PURE OP` declaration or import introduces a reference-distinguished pair into its effective family; and
- at operator applications in deterministic bodies and pure routine texts, where additional enclosing or nested declarations may affect the effective family.

Such a pair is rejected with `E-PURE-4`.

The Report’s independence and identification checks apply first. A pair already illegal under the Report remains illegal for that reason. The examples above describe signatures; they do not claim that both declarations may legally coexist in one Report range.

**Extent of the guarantee.** This rule prevents the specified reference-only overload distinction from being hidden by capture. It is not a general theorem that all operator identification is invariant under capture. Deproceduring and compound expressions can create other differences. Within an accepted deterministic body, identification uses the post-capture modes specified in §5.3.

No synthetic read-only reference mode or reference-provenance mode is introduced.


#### 2.13.6 Hips and initial values

`SKIP` in a strong `FUT M` position yields a future already completed with an undefined value of mode `M`. The initial content of a name generated with mode `REF FUT M` is such a completed future. No `FUT` value is ever a never-completing handle unless its computation diverges; awaiting therefore never blocks on an uninitialised future. `NIL` has no `FUT` or `PURE PROC` form.

#### 2.13.7 Transput

Values whose mode contains `FUT` or `PURE PROC` are not straightenable (RR 10.3.2.3) and may not be transput (`E-MODE-4`), consistent with the Report’s treatment of routines.

#### 2.13.8 Scope

A `PURE PROC` value has the semantic scope specified in §6.2.4. Relaxing preserves that scope.

A future has **fixed scope obligations established at initiation**. Those obligations shall satisfy the scope restrictions of every captured value dependency, including dependencies retained through pure closures, pure operations and other futures.

The obligations are not determined by the oldest captured environment, current physical reachability, or which captures the runtime has already discarded.

One specification-level formulation is:

```text
Allowed(f) =
    the intersection of the destination-environ permissions
    of all values captured by f
```

An empty set of captures imposes no additional restriction beyond primal permissions. An implementation may represent the obligations by suitable environment descriptors or equivalent constraint sets.

Environment identity and ancestry shall be used. Incomparable sibling environments shall not be collapsed into a single numerical depth.

The obligations remain unchanged when the future:

- begins running;
- completes;
- releases its input representations;
- becomes completed with failure.

Before publishing a successful result, the runtime shall establish that the result is valid wherever the future’s fixed obligations permit it to be observed. A result with stricter scope restrictions fails publication with class `scope`; that failure is retained and propagated like any other future failure.

Static proof may eliminate this check. Lack of static proof alone does not replace the required dynamic check.

Consequently, shareability establishes isolation of data access; it does not, by itself, establish unrestricted escape permission.


#### 2.13.9 Summary

```algol68
PURE PROC (REAL) REAL g = (REAL x) REAL: exp (- x * x);   # routine text qualified by its position, §6.3 #
PURE PROC (REAL) REAL h = sqrt;                          # identifier of an eligible standard routine, qualified likewise, §6.3 #
PROC (REAL) REAL k = g;                                  # relaxing (strong position): permitted #
PURE PROC (REAL) REAL m = k;                             # E-MODE-3: an unqualified routine value never becomes PURE #
FUT REAL f = ASYNC (g (0.5));
REAL r = AWAIT f + 1.0;                                  # (AWAIT f) + 1.0; monadic operators bind tightest #
REAL s = f + 1.0;                                        # error: no coercion from FUT REAL #
```

---

## 3. Rows, storage, and transput

### 3.1 Abstract storage model

The reference semantics distinguishes locations; values stored at locations; names denoting locations or sublocations; descriptors and element storage; routine values and captured environments; files, channels and other runtime objects. A machine pointer need not correspond one-to-one with a semantic location.

### 3.2 Concrete representations

A conforming implementation may use tagged heap objects, unboxed scalars, descriptors, closure records, owner-plus-offset interior references, and stack-resident objects with precise root metadata. No fixed object layout is normative. The runtime ABI shall be documented separately and versioned, and shall record the representation decisions required by §4.4.2 (inseparability) and §2.10 (scope information carried by names, routines and formats).

### 3.3 Row assignment and aliasing

Row assignment preserves Report value-assignment and flexibility semantics. Optimisation shall account for names of elements, names obtained through trimming, structured elements containing references, overlapping source and destination, changes of bounds and flexible storage. Copy-on-write is permitted only where reference identity and all permitted aliases retain their behavior, **including under concurrent mutation of the original name** (a dereferenced row value is a value at the instant of dereferencing, §4.4).

When a flexible name acquires new bounds, the new element storage shall be complete before the new descriptor is published, and descriptor replacement is inseparable (§4.4.2). Because transient names cannot be retained (§2.2), no retained name can refer into superseded element storage.

### 3.4 Slicing and selection

Whether slicing or selection yields a value or a name is determined by RR 5.3 and the mode of the primary, not by position relative to an assignment symbol. Bounds checks are emitted where required; elimination requires proof the check cannot fail (§0.6).

### 3.5 Array operations

The Standard Environment’s operators are implemented as specified. Generic elementwise lifting and scalar broadcasting are not Report facilities; they may be provided by an extension library (§9.4).

### 3.6 Internal parallelisation of row operations

Copies and element computations may be parallelised when the compiler establishes preservation of aliasing, effects, failure behavior, required ordering and results. Distinct destination elements alone are insufficient: a user-defined element operator may read or modify shared state, perform transput, synchronise, or fail. For qualifying operations the implementation may use chunking and SIMD. Chunk size and thresholds are performance parameters **only** for operations whose result is independent of association and evaluation order; floating-point reductions are not such operations (§5.12.3).

### 3.7 Formats

`FORMAT` values and format elaboration are implemented per RR 10.3.4. A compiled format may contain literal and control directives, executable embedded units, references to captured environments, and runtime-dependent repetitions. Compile-time parsing does not imply compile-time evaluation. String-to-format parsing, if provided, is an extension library facility.

### 3.8 Transput

The complete Standard Environment transput (RR 10.3), including file state, events, formatting, straightening and channels, is implemented. The runtime documents its synchronisation granularity. A channel or file lock provides mutual exclusion for consistency; it does not provide, and shall not be described as providing, deterministic ordering between otherwise unordered transput operations. Transput is never replayed because a speculative computation is retried.

**Events reported as mended.** An event routine that returns `TRUE` reports that it has mended the condition for which it was called (RR 10.3.1.3.cc). Wherever the Report’s transput routines then test the same condition again, PA/68 makes that test as the Report specifies, on the file and its book as they are at that moment. The Report tests again for `on logical file end`, `on physical file end`, `on page end` and `on line end` (RR 10.3.1.6.e–g, 10.3.3.1.a, 10.3.3.2.c) and for a character that cannot be converted on output (RR 10.3.3.1.b). If the test finds the condition again, and the state of the file is as it was when the routine was called, the event is **not mended**: the routine has changed nothing of the file, and the Report would call it again in the situation in which it was called before. The routine is then not called again: the elaboration fails with a failure outcome of class `event not mended` (§5.11.1), which is a program failure under §8.8. The origin position is that of the call of the transput or layout routine during which the event arose; the message names the event and the position in the file.

**The state of the file.** The state that is compared is what an event routine can change of a file and the Report’s transput routines read of it (RR 10.3.1.1, 10.3.1.3):

* the book linked to the file, that book’s logical end and its bounds at the current position (RR 10.3.1.5.e);
* the file’s current position;
* what has been written: the state has changed if anything has been written to the book through the file since the routine was called, also where the position is back where it was; a value that takes no room in the book, an empty string for one, writes nothing;
* the event routines of the file, its terminator and its conversion key, as the `on` routines, `make term` and `make conv` set them;
* the format associated with the file and the place reached in it.

The first two are what the test itself depends on; the others are what the Report’s routines read when they go on, the event routine that would be called next among them. The state is taken when the routine is called and again when the test is made, behind everything the Report’s routine does before it tests. The moods of the file are no part of it: an event routine that has only turned a mood of the file has changed nothing. The event routines, the terminator and the conversion key are compared by what they are, not by whether they were set: an event routine given to the file again and a terminator made again as it was are no change. Two routines are the same if they are composed of the same routine-text and the same environ (RR 2.1.3.5.a). A format is not compared in that way: every association of a format with the file is a change, whatever format is given. Reading is no change, and neither is a movement of the position that is taken back: a routine that has read, or has moved, and stands where it was called has left the file as it was. For the character error the character to be written belongs to the state as well.

**No retry limit.** That comparison alone decides. An implementation shall not limit the handling of events by a count of calls, an elapsed time or any other bound of its own: it shall not on such a ground stop calling an event routine, treat its `TRUE` as `FALSE`, take a default action or raise a failure. The resource limits of §8.7 are unaffected. If the condition recurs and anything of that state has changed, the Report’s rule applies as it stands: an event routine, not necessarily the same one, is called again (RR 10.3.1.6.dd), however often that happens. A routine that changes something of the file at every call and never mends the condition is therefore called without end, as the Report specifies: the rule ends only the repetition in which nothing changes. Since every implementation compares the same state, a program whose behavior is otherwise uniquely determined (§0.5) reaches this failure, given the same external inputs, in all configurations of §10.7 or in none, with equivalent failure outcomes.

**A format that begins again.** Where the routine for `on format end` returns `FALSE`, the format begins again (RR 10.3.1.3.cc, 10.3.5.b). So it does where the program has given the file no routine for that event: the default routine returns `FALSE`. If the format then comes to its end once more while the same value is still waiting for a picture, and the state of the file is as it was when the routine was called, the routine is not called again: the elaboration fails with a failure outcome of class `event not mended`, as after `TRUE`. Once the value has been transput the comparison is over, also where the value took no room in the book; the next value that meets the end of the format begins a new one. A change of the program’s variables alone, on which a replicator or a format pattern may depend, is no change of the file.

**What the rule leaves alone.** A routine that mends the condition is unaffected, whether it moves the position (`newline`, `newpage`, `set`, `reset`, `backspace`), links the file to another book, or supplies a character that can be converted; the Report’s page-heading routine (RR 10.3.1.3.cc) is of this kind. So is a routine that ends in a jump, for every event: nothing begins again after it, and where a later transput meets the same condition, the routine is called. So is a routine that returns `FALSE`, except that the format which then begins again is subject to the rule above. So is a routine that returns `TRUE` having changed the state of the file without mending the condition, for instance one that gives the file another event routine: an event routine is called again, and it is the one just given. Because the test is made on the book as it then is, a book that another agent is still extending—a file being written, a pipe, a terminal—is mended once more of it has arrived, and the test waits wherever input on that channel waits (§8.2). A routine that has to wait for a writer, an operator or a sibling constituent therefore waits before it returns `TRUE`; the rule puts no limit on how long that takes. Where the Report does not test again after `TRUE`—`on value error`, a character error on input, the logical end reached by `set` (RR 10.3.1.6.i)—transput continues as the Report specifies.

**Relation to the Report.** For `on format end` the Report already proceeds in this way: if the routine returns `TRUE` without having provided a new format, `undefined` is called (RR 10.3.1.3.cc, 10.3.5.b). PA/68’s policy for that call of `undefined` is the same failure, of class `event not mended`. For the other events the rule is the documented departure of §0.4. The rule for a format that begins again is a departure as well: after `FALSE` the Report defines the repetition and calls the routine at every end. The Report’s routines call an event routine again and loop “until the matter is resolved” (RR 10.3.1.6.dd and the remark before 10.3.1.6.e); where the routine would go on returning `TRUE` with nothing changed, PA/68 gives a failure in place of a loop that never ends. A program that relies on the repeated call of a routine that changes nothing of the file is nevertheless defined by the Report, and fails in PA/68: one whose routine returns `TRUE` a counted number of times before it returns `FALSE` or jumps, and one that polls for input by returning `TRUE` at once; and one whose routine for `on format end` returns `FALSE` a counted number of times, while nothing of the file changes, before it gives the file a format or jumps. Such a program has to be rewritten so that the routine repeats or waits by itself and returns `TRUE` only when it has mended the condition, or has at least changed the state of the file. In the last case the routine gives the file a format, which is always a change, whatever format is given. A routine that gives the file another event routine and returns `TRUE`, which this section counted among them before Amendment 6, is no longer one of them. A program that reaches the failure is category 4 in §10.4.

---

## 4. Report concurrency and implementation parallelism

### 4.1 Ordinary collateral elaboration

Operands of formulas, actual parameters, display units and the units of non-parallel collateral clauses are elaborated collaterally (RR 2.1.4.2). Serial source-order elaboration is one permitted merging of such actions, and the Report promises no concurrent progress for them.

**Selected alternative (manifest).** PA/68 elaborates ordinary collateral constituents in source order as its documented default, except where the compiler proves under §6.5 that a different order or concurrent elaboration is unobservable. A program whose completion depends on concurrent progress of non-parallel collateral constituents (for example busy-waiting on a variable set by a sibling operand) relies on an unspecified property and is category 4 in §10.4. No operating-system thread is created for a constituent unless required.

### 4.2 Parallel clauses and semaphores

A parallel clause is a `PAR`-prefixed **void** collateral clause (RR 3.3). Its constituents require concurrent progress: the implementation shall not transform a parallel clause into whole-branch sequential execution where that could prevent progress or alter permitted behavior.

The runtime provides RR 10.2.4 completely: `MODE SEMA = STRUCT (REF INT F)`, the operators `LEVEL` (`INT` → `SEMA` and `SEMA` → `INT`), `UP` and `DOWN`. `UP`, `DOWN` and `LEVEL` are inseparable actions and carry the ordering of §4.4.3.

### 4.3 Termination, halting, and deadlock

**Termination by jumps.** RR 2.1.4.3 and 5.4.4: a jump out of a parallel or collateral clause terminates the elaboration of the sibling constituent actions. This is required behavior. The task runtime shall provide cancellation points sufficient to terminate a constituent blocked in `DOWN`, suspended at a join, or executing ordinary code within bounded time; a constituent blocked in external transput shall be terminated when the operation returns or is interrupted, and the affected file shall be left in a consistent documented state. A terminated constituent performs no further language-visible effects. A constituent inside a call of foreign code is terminated when that call returns, and a jump or a failure that arises in a routine which the foreign code has called back takes effect at the same return (Companion F §5.4, §5.6).

**All constituents halted.** The Report leaves undefined the situation in which every constituent of a parallel clause is halted at `DOWN`. PA/68 policy (recorded under §0.7): when every live logical task of the program is blocked on semaphores and no pending transput, future or external event can unblock any of them, the runtime raises a program failure of class `deadlock` with the positions of all blocked tasks.

**Durable callbacks.** An external event can unblock a task for as long as something exists that can bring one about. A durable callback—a routine that the program has handed to foreign code to call until the program releases it (Companion F §4.4)—is such a source from its creation to its release: foreign code may call it at any moment, and the call may perform an `UP`. While at least one exists, the condition above does not hold, whether or not foreign code will in fact call: a program all of whose logical tasks are blocked waits, and no failure is raised. A program that is deadlocked and still holds a durable callback therefore waits instead of failing; that is accepted, because the opposite rule would fail every program that waits to be called back. From the release of the last durable callback the condition is assessed as for a program that never had one: if every live logical task is blocked at that moment, or comes to be, `deadlock` is raised. For a program without durable callbacks nothing changes. An implementation may offer a diagnostic aid that shows what a waiting program waits for—the positions of the blocked tasks and of the durable callbacks, on a signal or after a time the user has chosen—provided that it changes no outcome; such an aid is not a conformance requirement. This policy is recorded under §0.7.

**Failure in a constituent.** A failure in one constituent of a Report parallel clause is a program failure (§8.8); sibling constituents are terminated as above. The failure does not wait for a call of foreign code in which a sibling is: the program ends with that call in progress, and so does a program that jumps to `stop` (Companion F §5.4).

**Failures in several constituents.** Because termination is bounded but not instantaneous, other constituents—of the same parallel clause or of different ones—may fail before they are terminated, and on several workers two constituents may fail at once. Exactly one of these failure outcomes becomes the program failure and is reported under §8.8; **which one is unspecified**. It shall be the outcome of a failure that occurred in that execution; an implementation normally takes the first it detects, and shall not defer termination in order to choose. The others are discarded and are not program failures; an implementation may list them on a diagnostic channel, as §8.9 permits for abandoned failures. Each candidate is the first failure under some permitted merging of the constituents’ actions (§4.4.3), so the choice adds no outcome that Report concurrency does not already admit (§0.5(3)); it may vary with worker count and schedule. `DPAR` selects by index (§5.11.2), and still does so inside a constituent, where its outcome becomes that constituent’s failure. A Report parallel clause cannot select by index: its constituents share storage, perform transput and synchronise, so waiting for a lower-numbered sibling could add effects or never end. This policy is recorded under §0.7. A program in which more than one constituent can fail is category 4 or 5 in §10.4; its tests accept any of its possible failure outcomes, compared by the equivalence of §5.11.1, as in §10.7.

**Failure and deadlock.** The condition for `deadlock` is assessed only while no failure has occurred. After a failure, constituents halted at `DOWN` are terminated like any others, even if only the failed constituent could have released them; the program failure is the one chosen above and is never of class `deadlock`. Conversely, once that condition holds no logical task is executing, so no failure can follow it: `deadlock` is then the program failure, a single failure outcome however many tasks are blocked.

### 4.4 Memory model for Report concurrency (PA-MM)

#### 4.4.1 Purpose

RR 2.1.4.2 defines collateral and parallel elaboration as actions “merged in time” at the granularity of *inseparable* actions, and leaves to the implementation which actions are inseparable (other than the semaphore operations). PA-MM fixes PA/68’s choices so that users can reason about shared-storage programs, tests can be classified (§10.4), and the backend obligation of §4.6 is well defined.

#### 4.4.2 Inseparable actions

The manifest declares an **inseparability width** *W* (bits; recommended ≥ 64). The following are inseparable:

|Id|Action|
|-|-|
|I1|assignment to, or dereferencing of, a name whose referent mode is `INT`, `REAL`, `BOOL`, `CHAR`, `BITS`, `BYTES` or a `LONG`/`SHORT` variant whose representation does not exceed *W*|
|I2|assignment to, or dereferencing of, a name of mode `REF REF …` (the stored value is a name)|
|I3|assignment to, or dereferencing of, a name whose referent is a routine value, a format value, or a union value, with respect to the internal consistency of the stored value (code/environment pair; tag/payload)|
|I4|replacement of the descriptor of a flexible name, including publication of complete new element storage (§3.3)|
|I5|`UP`, `DOWN`, `LEVEL` (RR 10.2.4)|
|I6|initiation of a collateral or parallel clause, completion (join) of such a clause, and termination by jump|

Assignment of a structured or multiple value is **not** inseparable: it consists of inseparable component actions (I1–I3 per component, I4 for descriptors) in an unspecified order. Elementary values wider than *W* are implementation-documented; the reference implementation treats all elementary assignments as inseparable. I3 is a safety requirement: no interleaving may expose a torn routine, format or union value.

#### 4.4.3 Ordering: interleaving at inseparable-action granularity (SC-IA)

For every Report-defined execution, the language-visible behavior shall be that of some single total order (an *interleaving*) of the inseparable actions of all concurrently elaborated actions such that:

1. the serial order of actions within each serially elaborated construct is respected;
2. synchronization constraints are respected: `DOWN` completes only when the level is positive and then decrements it; a clause’s constituents start after its initiation and complete before its completion; a terminated action performs no further inseparable actions;
3. each dereferencing yields the value of the most recent assignment to the same location in the interleaving (or the initial content).

SC-IA is the Report’s model and PA/68’s baseline. Consequences: no out-of-thin-air values; no cross-location reordering visible to any task; a race between two inseparable assignments leaves one of the two values; a race between a reader and a stowed assignment may observe a mixture of old and new components, each component whole.

**Happens-before** (for reasoning): program order; initiation → constituents; constituents → completion; `UP` → the `DOWN` it enables; terminating jump → sibling termination; and, for the extension, child-task start/join and future completion → `AWAIT` (§5.10). Two accesses to one location are *conflicting* if at least one is an assignment. A program is **data-race-free (DRF)** if every pair of conflicting accesses in every execution is happens-before ordered. DRF programs have exactly their Report serial/synchronised semantics; racy programs have the SC-IA outcome set.

#### 4.4.4 Implementation obligations

* Every access to a *potentially shared* location shall be compiled so that all target-hardware executions are SC-IA-equivalent (on typical hardware: sequentially consistent atomic loads and stores, or stronger). A location is potentially shared unless escape analysis proves that it is reachable from only one logical task; locations reachable from the environ of any parallel-clause constituent, or from heap storage reachable therefrom, are potentially shared. Stack residence is irrelevant to sharing (§4.5).
* A program containing no parallel clause and no system task (§4.9) is single-task; ordinary code generation applies throughout.
* The compiler shall not introduce assignments (no speculative stores, no store widening that touches an adjacent location, no read-modify-write of a containing word for sub-word fields) and shall not introduce loads that could fail.
* Backend non-aliasing, immutability or race-freedom assumptions require source-level justification.

#### 4.4.5 Relaxed performance mode (explicit opt-in)

An implementation may offer a recorded option `memory model = relaxed` under which unsynchronised accesses are compiled as plain accesses. It shall still guarantee I1–I6 inseparability, per-location coherence, release/acquire ordering for I5 and I6, and SC-IA semantics for DRF programs. Racy programs may then exhibit non-interleaving outcomes; such executions are **not** Report-compatible and are classified category 6 (§10.4). The option is never a default of the Report profile and never silent (§7.5).

#### 4.4.6 Litmus examples

```algol68
# L1 — store buffer. SC-IA outcomes for (r1, r2): (0,1), (1,0), (1,1). (0,0) is not a Report outcome. Category 2. #
INT x := 0, y := 0, r1 := -1, r2 := -1;
PAR ((x := 1; r1 := y), (y := 1; r2 := x));
print ((r1, r2))

# L2 — message passing with a semaphore. DRF; prints 42. Category 1. #
SEMA ready = LEVEL 0; INT data := 0;
PAR ((data := 42; UP ready), (DOWN ready; print (data)))

# L3 — racing stowed assignments. Component-wise: (1,1), (2,2), (1,2) or (2,1). Category 2. #
MODE PT = STRUCT (INT x, y); PT p := (0, 0);
PAR (p := (1, 1), p := (2, 2));
print ((x OF p, y OF p))

# L4 — all constituents halted. Report-undefined; PA/68 raises `deadlock`. Category 4. #
SEMA s = LEVEL 0;
PAR (DOWN s, DOWN s)
```

### 4.5 Effect independence

For an evaluation *u*, an effect description may include semantic locations read and written, transput, synchronization, allocation and identity-sensitive operations, nonlocal control transfers, potential failures and blocking. For ordinary memory effects a sufficient independence condition between *u* and *v* is

```text
W(u) ∩ (R(v) ∪ W(v)) = ∅   and   W(v) ∩ (R(u) ∪ W(u)) = ∅
```

over all relevant semantic locations, including stack-resident ones; “allocated on the heap” is not the definition of “shared”. Other effect classes need their own conditions. Independence is sufficient for many reorderings but is not a complete definition of Report legality.

### 4.6 Shared storage implementation

The implementation shall choose synchronization, access widths and memory-ordering operations sufficient for §4.4. It shall not compile a Report-defined program into a lower-level data race whose behavior is undefined by the backend language or IR.

### 4.7 No implicit transactional language semantics

Ordinary collateral clauses and parallel clauses are not transactions. This specification specifies no automatic rollback, source-ordered transactional commit, or automatic replay after conflicting accesses. Speculation may be used internally only when all observable behavior is proven preserved.

### 4.8 Safe speculation requirements

Internal speculation shall not publish effects before they are known valid, and shall account for writes, allocation and identity, input and output, synchronization, nested tasks, failures, nonlocal control transfer and termination. Input shall not be consumed speculatively without an adequate protocol; output shall not be duplicated by replay; a speculative failure shall not become authoritative before validation; divergence of unused speculative work shall not force divergence of the source computation. No STM subsystem is required.

### 4.9 Program structure

RR 10.1 defines a program text as the standard, library and system preludes followed by a parallel clause of the system task list (RR 10.4) and the user tasks, each user task consisting of the particular prelude, the particular program and the particular postlude (RR 10.5). PA/68 baseline:

* exactly one user task; the system task list is empty (manifest-recorded; multiple user tasks are deferred, Appendix B);
* the particular prelude and postlude are elaborated as specified, including the standard files and the `stop` label whose postlude locks `stand in`, `stand out` and `stand back`;
* the library prelude (RR 10.1.1) is the normative hook for extension libraries (§9.4);
* program completion is completion of the user task’s particular postlude; §8.9 governs what happens to extension futures then.

### 4.10 Separate compilation and modules

The Report names independent compilation as a design aim (RR 0.1.4.3) but defines no module facility. Any PA/68 facility for separately compiled units, imports, interface descriptions and contract declarations is an **implementation facility outside the Report**, documented separately, available to programs of both profiles, and never affecting the meaning of a complete Report-profile program text. A module itself is extended-profile text in every compilation that reads it (§0.3): no module is written in the Report profile, and none exports to an extended-profile unit an indication that is reserved there (§1.7). Interface descriptions carry profile, exported indications, routine modes including qualifiers, and the trust marking of §6.3.

**Labels and completers in a module.** A module has a **prelude**, whose declarations it may publish to the units that access it, and may have a **postlude**; the facility’s own document (companion document M) defines both and says when each is elaborated. The prelude and the postlude are sequences of the declarations and units admitted there, separated by go-on symbols. Neither is a series of the Report (RR 3.2.1.b): no label definition shall stand before one of those declarations or units, and no completer (`EXIT`) shall stand between two of them. A module in which one does is rejected with `E-SYN-54`.

**What the rule leaves alone.** An enclosed clause or a routine text inside a declaration or a unit of a prelude or a postlude is the Report’s without change: its series may define labels and contain completers, and a jump to such a label is elaborated as the Report specifies (RR 5.4.4.2). Whatever a label at the level of the prelude would have allowed is therefore written by enclosing the units concerned in a closed clause. The rule concerns where a label is defined, not where one is applied: whether a jump may leave a module for a label defined outside it, `stop` (§4.9) among them, remains the facility’s own matter and is not changed here.

**Why a module defines no labels of its own.** In a series of the Report no declaration follows a label definition (RR 3.2.1.b). A label in a prelude could therefore stand only after the last declaration, where a closed clause serves as well, so the rule takes nothing away that cannot be written in another way. A label there would moreover not be sound. A jump terminates the elaboration of the series that defines its label and continues it from the label (RR 5.4.4.2), which presupposes that this series is still being elaborated; in a program of the Report the scope conditions (§2.10) ensure that, because a routine which applies a label cannot be called once the range that defines the label has been left. A prelude is different: what it declares stays in use after its elaboration has been completed. A published routine called then, or the postlude, could jump to a label of the prelude and would enter a series whose elaboration is over. The facility’s precedents are defined accordingly, the modules proposal of Lindsey and Boom (4.9.1 e and f) and GNU Algol 68 (see References). GNU Algol 68 compiles the stage-0 sources (Companion F §11), so a module that PA/68 accepted and GNU Algol 68 rejected could not be part of them.

**Relation to the Report.** The Report defines no module, so the rule restricts an implementation facility and departs from nothing: it is neither a selected alternative nor a documented departure under §0.4. A particular program (RR 10.1.1) is no module, and its enclosed clause is the Report’s, with its labels and completers; the meaning of no complete Report-profile program text changes.

---

## 5. Deterministic parallel extensions **[EXT]**

### 5.0 Conservative eligibility checking

All extension eligibility checks are static and conservative unless an explicitly documented dynamic-isolation facility applies.

The checks comprise:

- mode equivalence, well-formedness and shareability;
- lexical identification and operation eligibility;
- capture-mode checks;
- binding-readiness checks;
- permitted recursive closure-group formation;
- the syntactic effect restrictions and declared purity contracts;
- result-mode restrictions.

Shareability is a property of modes. **Eligibility as a whole is not solely a property of modes**: it also depends on bindings, declaration elaboration and closure initialization.

The required checks shall be specified by terminating judgments over finite mode graphs, syntax, bindings and declared contracts. They need not prove arbitrary semantic purity, termination, or absence of aliasing.

A construct whose eligibility cannot be established is rejected with the applicable diagnostic. This restriction applies to extension constructs; it shall not become a reason to reject an otherwise legal Report-profile program.


### 5.1 Design principle

The deterministic extensions use **isolation**: branches compute over immutable shared inputs and task-private mutable state and communicate only through structured results. Shared mutable communication belongs to Report concurrency (§4), not to this subset. There is no speculation, rollback or replay.

### 5.2 Shareable modes and values

A mode `M` is **shareable** iff one of:

* `M` is `INT`, `REAL`, `BOOL`, `CHAR`, `BITS` or `BYTES`, of any size (`LONG`/`SHORT`);
* `M` is `[…] M1` (any dimensionality) and `M1` is shareable;
* `M` is `STRUCT (M1 f1, …, Mn fn)` and every `Mi` is shareable;
* `M` is `UNION (M1, …, Mn)` and every `Mi` is shareable;
* `M` is `PURE PROC …` (any parameter and result modes);
* `M` is `FUT M1` (`M1` shareable by §2.13.2).

Hence `COMPL` and `STRING` (value mode `[] CHAR`) are shareable. A mode that contains `REF`, unqualified `PROC` or `FORMAT` anywhere other than in the parameter and result signatures of a `PURE PROC` constituent is not shareable; therefore `FILE`, `CHANNEL`, `SEMA`, names into caller storage and routine variables are not shareable.

A **shareable value** is a value of a shareable mode. By §6.2 a `PURE PROC` value retains only shareable values, so a shareable value never reaches mutable storage: concurrent readers cannot observe mutation or invalid lifetime. Where the implementation shares storage between a row value and a name (copy-on-write), it shall preserve value semantics under concurrent mutation (§3.3). Any additional shareable category requires a documented representation and lifetime rule.

Shareability of recursive modes is the greatest fixed point of the rules in this subsection, over modes that satisfy the well-formedness requirements. The implementation shall use a terminating finite-graph decision procedure.

A `PURE PROC` constructor is a shareable leaf for this decision. Its parameter and result signatures may contain `REF` or other non-shareable modes; those signatures do not themselves constitute retained data. Its actual captured data must satisfy §6.2.

“Contains no names” concerns data accessible through source-language operations. Runtime scope descriptors, future-state machinery and private closure-construction slots are not source-language names. Such implementation metadata shall not provide a means to access mutable caller storage.

No incomplete closure group is a publishable shareable value.


### 5.3 Capture and inputs

A **deterministic body** is a `DPAR` unit, a `DPAR FOR` body, or the enclosed clause of an `ASYNC` (§5.8). A **free identifier** of a body is an identifier applied in it and declared outside it. Capture happens in the creating task, at **initiation** of the construct, in the order of first textual application, before any child starts.

#### 5.3.1 Capture rules

|Rule|Free identifier of mode|Captured as|Inside the body the identifier denotes|
|-|-|-|-|
|C1|shareable `M`|the value|a value of mode `M`|
|C2|`REF M`, `M` shareable (a plain variable, a `REF` parameter, or any identifier ascribed a name)|**by value**: the name is dereferenced once at initiation, exactly as by `SNAPSHOT` (§5.3.2)|a value of mode `M` — not a name|
|C3|anything else: `REF M` with `M` not shareable, `REF REF …`, unqualified `PROC …`, `FORMAT`, `FILE`, `CHANNEL`, `SEMA`, `REF` to any of these|—|rejected: `E-CAP-1` (routine or format), `E-CAP-2` (name to non-shareable referent)|
|C4|label|—|rejected: `E-CAP-3`|
|C5|mode indications, field selectors, priorities|not values; identified as in the Report|unchanged|
|C6|operators|identified as in the Report; the identified operation shall be `PURE OP` or in the deterministic primitive set (§5.12)|otherwise `E-CAP-4`|

- **C1:** capture the already-ascribed shareable value. Copying a parameterless routine value does not deprocedure it.
- **C2:** capture the value obtained by the specified dereferencing. Apply the Report’s deflexing rules when determining the resulting plain value mode. This does not authorize implicit capture through additional `REF` layers.
- **C6:** identify the operation using the Report rules and §2.13.5. An external `PURE OP` is also a closure dependency: its completed frozen routine value must be available at initiation.

Eligible Standard Environment primitive applications are statically bound facilities under §5.12. Their special eligibility shall not be defeated merely because the Report environment gives the corresponding routine an unqualified routine mode.

That exception does not qualify an arbitrary first-class unqualified routine value. For example, a user identity ascribed an unqualified routine value does not acquire primitive status merely because that value originated from a standard mathematical routine.

The identifier of an eligible standard routine that is qualified by its position (§6.3) is such a statically bound facility as well. It yields a `PURE PROC` value, which is shareable (§5.2), and it is no free identifier of unqualified routine mode under C3: `E-CAP-1` does not apply to it, in a deterministic body or in a pure routine text.

C2 is the only place where the extension dereferences a name “for you”; it is required by the construct and therefore permitted under the principle of Release 1.1. Because a captured identifier is a value inside the body, `x := …`, `x[i] := …`, `f OF x := …` and `x :=: y` on captured identifiers are mode errors; the compiler shall report them as `E-EFF-1` with a message naming the capture rule rather than as a generic mode mismatch. Capture does not change the meaning of any Report identity relation: there are simply no caller names inside the body.

#### 5.3.2 `SNAPSHOT`

`SNAPSHOT` is a monadic operator identified for every operand mode `REF M` with `M` shareable (`E-CAP-2` otherwise). It yields the value referred to by the name at that instant, with the same semantics as strong dereferencing (a flexible name yields a plain row value; a `REF REF M` operand is firmly dereferenced to `REF M` first). It exists to make a snapshot explicit, to snapshot subnames (`SNAPSHOT a[1 : k]`, `SNAPSHOT f OF s`), and to assert shareability where the capture rule does not apply—notably in `PURE` routine texts (§6.2), where free variables are prohibited. `SNAPSHOT` inside a pure routine cannot legalize a prohibited free name. Snapshot it in the enclosing computation first.

#### 5.3.2a Binding readiness

Before capture begins, every captured value binding and every captured name binding shall be **ready**: its required ascription has completed.

Readiness of a name binding means that the identifier has been ascribed its name. It does not assert that the referent contains a defined value; undefined contents remain governed by the applicable failure policy.

Readiness shall be established by a documented static judgment. Sufficient cases include:

- already-ascribed formal parameters and loop identifiers;
- values in an already-frozen pure environment;
- bindings in declarations known to have completed before initiation;
- fully initialized imports;
- completed recursive closure groups.

Textual visibility alone is insufficient. A forward-identified binding is not ready merely because its declaration occurs in the same range.

A task capture whose readiness cannot be established is rejected with `E-CAP-5`. A scheduler shall not be used to make an otherwise unready capture valid.

#### 5.3.2b Identification inside a deterministic body

C2 deliberately changes the binding available inside the body from a name to a value.

Identification, selection, slicing, balancing and coercion insertion inside the body therefore use that **post-capture value mode**, subject to §2.13.5.1.

There is no hidden retained caller name, read-only reference, or reference provenance that can be recovered through:

- a field selection;
- a slice or trim;
- a balanced clause;
- an operator application;
- an ordinary or pure routine call.

A reference parameter shall not be satisfied by silently manufacturing a name for a captured value. Uses that require the captured identifier to denote a name are diagnosed as `E-EFF-1`.

A programmer needing mutable working storage shall explicitly generate task-private storage and initialize it from the captured value.

#### 5.3.3 Explicit capture lists

The Report’s identity declarations serve as an explicit capture list; no dedicated syntax is introduced:

```algol68
REF [] REAL buf = HEAP [1 : n] REAL;  ... fill buf ...
INT k := 10;
FUT REAL s =
  ( [] REAL window = SNAPSHOT buf [1 : k];      # explicit snapshot in the parent #
    INT kk = k;                                  # explicit value capture #
    ASYNC (sum (window) / kk) );
k := 0                                           # does not affect s #
```

Without the closed clause, `ASYNC (sum (buf [1 : k]) / k)` is also legal: `buf` (mode `REF [] REAL`, referent shareable) and `k` (`REF INT`) are captured by value under C2, so the body sees `buf` as a `[] REAL` value and `k` as an `INT`. The explicit form documents intent and controls the snapshot extent.

#### 5.3.4 Static prohibition list

|Code|Check (any deterministic body)|
|-|-|
|`E-CAP-1`|free identifier of unqualified routine or format mode|
|`E-CAP-2`|free identifier of mode `REF M` with `M` not shareable, or `SNAPSHOT` of such a name|
|`E-CAP-3`|jump to a label declared outside the body|
|`E-CAP-4`|operator identified to an operation that is neither `PURE OP` nor in §5.12|
|`E-CAP-5`|capture of a binding whose readiness cannot be established (§5.3.2a)|
|`E-EFF-1`|assignation, identity relation, or name-yielding use of a captured identifier|
|`E-EFF-2`|call of a transput routine, or use of a `FILE`, `CHANNEL` or `FORMAT` value|
|`E-EFF-3`|`UP`, `DOWN`, `LEVEL`, or any `SEMA`-valued expression|
|`E-EFF-4`|call of a routine value whose mode is not `PURE PROC` (standard routines per §5.12)|
|`E-EFF-5`|`PAR` clause inside the body, or as the clause after `ASYNC` (§5.8)|
|`E-EFF-6`|body result mode not shareable (would publish a mutable name or an unqualified routine)|
|`E-EFF-7`|`DPAR`, `DPAR FOR` or `ASYNC` in a position that is not strong, or in a void position|
|`E-EFF-8`|`FUT VOID`|
|`E-PURE-4`|operator application whose effective family is reference-distinguished (§2.13.5.1)|

Allowed: computing over captured values; generators (`LOC`, `HEAP`) and assignation to names created inside the body; calls of `PURE PROC` values and `PURE OP` operations; nested `DPAR`, `DPAR FOR`, `ASYNC`; `AWAIT` of any future value; local jumps, loops, completers; ordinary collateral clauses (elaborated in the selected serial order of §4.1 unless proven independent).

### 5.4 Task-private mutation and the isolation lemma

A deterministic task may allocate and mutate working storage. **Isolation lemma:** every name reachable inside a deterministic body was created by a generator elaborated by that task (directly or inside a `PURE` routine it called) or is `NIL`. This covers frozen operator closures and fully frozen recursive groups. Internal construction slots are inaccessible to source code. Proof sketch: names cannot enter through captures (C1–C3), through `AWAIT` or child results (shareable), or through `PURE` routines’ captured environments (§6.2); `PURE` routines receive names only as arguments from the task itself; generators yield fresh names. Hence all writes in a body are task-private, and nothing outside can alias them. Publication (§5.10) converts the result to a shareable value; private storage is reclaimed by ordinary runtime rules.

### 5.5 `DPAR`

```algol68
DPAR (u1, u2, …, un)        # n ≥ 2, strong position of row, structure mode #
```

Elaboration: (1) capture inputs (§5.3); (2) create one logical child task per unit, numbered by source position; (3) elaborate each unit in its child under §5.3.4; (4) join and select the outcome (§5.11); (5) yield the contextually required value. The required mode is a row mode (each unit strong in the element mode) or a structure mode (each unit strong in the field mode), following RR 3.3 display rules; `DPAR` in a void position is rejected (`E-EFF-7`) because an isolated void computation has no language-visible effect except failure or divergence.

Children are made available for concurrent scheduling; a one-worker execution is conforming; children may be executed inline when results, failure selection and isolation are preserved. `DPAR` promises nothing about processor occupancy.

```algol68
MODE PAIR = STRUCT (REAL left, REAL right);
PURE PROC g = (REAL x) REAL: exp (- x * x);
PURE PROC integrate = (PURE PROC (REAL) REAL f, REAL a, b, INT n) REAL:
  BEGIN REAL h = (b - a) / n; REAL s := 0;           # s is a private name #
        FOR i TO n DO s +:= f (a + (i - 0.5) * h) OD;
        s * h
  END;
PAIR halves = DPAR (integrate (g, 0, 1, 1000), integrate (g, 1, 2, 1000));
[] REAL same  = DPAR (integrate (g, 0, 1, 1000), integrate (g, 1, 2, 1000));
```

The same two units build a structure or a row according to the required mode (§2.8). A rejected use:

```algol68
INT total := 0;
DPAR (total := 1, print ("x"))     # E-EFF-1: total is captured by value; E-EFF-2: print; E-EFF-7: void position #
```

### 5.6 `DPAR FOR`

```algol68
DPAR FOR i FROM a BY b TO c DO body OD      # strong position of mode [] M; body strong in M #
```

Let *n* be the number of iterations the corresponding Report loop (RR 3.5, without `WHILE`) would perform; `FROM` and `BY` default to 1; a zero step is a failure of class `loop step`. The clause creates *n* logical children, the *k*-th with the loop identifier bound to the *k*-th control value (an `INT` value, as in RR 3.5), and yields a row with bounds `[1 : n]` whose *k*-th element is the result of the *k*-th body. Children are numbered by *k* for §5.11. An empty iteration yields `[1 : 0] M`. The loop identifier is captured under C1. The body is a serial clause and may contain declarations.

```algol68
[] REAL xs = read values;                                      # a shareable row value #
[] REAL ys = DPAR FOR i FROM LWB xs TO UPB xs DO g (xs [i]) OD;   # bounds [1 : UPB xs - LWB xs + 1] #
[] REAL zs = ys [@ LWB xs];                                    # re-bound if the original bounds are wanted #
```

`DPAR FOR` is the scalable deterministic construct; the extension libraries of §9.4 are built on it.

### 5.7 Nested determinism

Bodies may create nested `DPAR`, `DPAR FOR` and `ASYNC` tasks; their results are shareable and may be published. The logical task path (§8.8) records nesting.

```algol68
PURE PROC fib = (INT n) INT:
  IF n < 24 THEN serial fib (n)
  ELSE [] INT parts = DPAR (fib (n - 1), fib (n - 2)); parts [1] + parts [2]
  FI
```

### 5.8 `ASYNC` and `FUT`

```algol68
ASYNC enclosed-clause        # strong position of mode FUT M; the clause is strong in M #
```

Captures inputs (§5.3), starts an isolated computation of the clause, and yields a `FUT M`. The body is subject to §5.3.4. A future holds exactly one eventual outcome: a shareable value of mode `M`, or a failure outcome (§5.11.1). Its retained data is lifetime-safe by construction (shareable values contain no names), so a future may outlive its creating scope with the fixed scope obligations of §2.13.8; this does not authorise any Report name escape (§2.13.8).

```algol68
INT n := 1000; REAL scale := 2.5;
FUT REAL area = ASYNC (scale * integrate (g, 0, 1, n));   # n, scale captured by value now #
n := 0; scale := 0;                                       # irrelevant to area #
REAL other = expensive serial work;
print ((AWAIT area + other, newline))
```

**The clause.** The clause after `ASYNC` is an enclosed clause, in the brief or in the bold style (§1.6): one of the Report’s (RR 1.2.2.A), or a `DPAR` or `DPAR FOR` clause. It is strong in `M`, and `M` is never `VOID` (§2.13.2). That settles what each kind of clause is in this position, and no check is added for any of them:

- A **closed clause** is the body as it was.
- A **conditional**, a **case** and a **conformity clause** (RR 3.4.1) are balanced as in any strong position: every alternative is strong in `M` (§2.6).
- A **collateral clause** is a display (§2.8; RR 3.3.1.d, e): a row display or a vacuum where `M` is a row mode, a structure display where `M` is a structure mode. For any other `M` the Report has no collateral clause, and it is rejected. A display is one body and one task. Its units are elaborated in that task, as the units of a collateral clause inside a body are (§5.12.2); `DPAR` is the construct that makes a task of each unit.
- A **`DPAR`** or a **`DPAR FOR` clause** is the body as it is where a closed clause encloses it (§5.7): `ASYNC DPAR (u1, u2)` is `ASYNC (DPAR (u1, u2))`.
- A **loop clause** and a **parallel clause** are void in the Report’s syntax (RR 3.5.1.a, 3.3.1.c). Neither is strong in a mode that is not `VOID`, and each is rejected after `ASYNC` as a void clause is wherever a value is required; a parallel clause is a `PAR` clause of a deterministic body besides (`E-EFF-5`). A loop that works on private storage is written inside a closed clause that yields a value. An `ASYNC` in a void position is `E-EFF-7` whatever its clause.

An access clause, which the module facility has as an enclosed clause of its own (companion document M), may be the clause as well; that document says what it yields and when it is refused inside a deterministic body.

**The whole clause is the body.** The clause is the deterministic body (§5.3), all of it. The enquiry clause of a choice clause, the units of a display and the `FROM`, `BY` and `TO` units of a `DPAR FOR` are elaborated in the isolated computation and not by the creating task: their free identifiers are captured at initiation like those of every other part of the body, they are subject to §5.3.4, and a failure in them is the outcome of the future (§5.11.1). Where `ASYNC` stands, nothing but the capture is elaborated. A choice that the creating task is to make is written around the `ASYNC`: the alternatives of a choice clause in a strong position of mode `FUT M` are strong positions of that mode (§1.6, §2.6).

```algol68
[] INT a = (1, 2, 3); INT k := 4, n := 1000; BOOL fine := TRUE;
FUT REAL r = ASYNC IF fine THEN integrate (g, 0, 1, n) ELSE integrate (g, 0, 1, 10 * n) FI;   # fine and n captured by value now #
FUT REAL s = ASYNC (fine | integrate (g, 0, 1, n) | integrate (g, 0, 1, 10 * n));           # the same in the brief style #
FUT STRING t = ASYNC CASE k IN "one", "two", "three" OUT "many" ESAC;                       # a case clause, strong in [] CHAR #
FUT [] REAL two = ASYNC (integrate (g, 0, 1, n), integrate (g, 1, 2, n));                   # a row display: one task; DPAR makes two #
FUT [] REAL ys = ASYNC DPAR FOR i TO n DO g (i / n) OD;                                     # ASYNC (DPAR FOR … OD) #
FUT INT f = ASYNC IF a [k] > 0 THEN 1 ELSE 2 FI;             # the bounds failure is the outcome of f and is met where f is awaited #
FUT INT h = IF a [k] > 0 THEN ASYNC (1) ELSE ASYNC (2) FI;   # the enquiry is elaborated here: the creating task fails #
FUT INT bad = ASYNC FOR i TO n DO SKIP OD;                   # rejected: a loop clause is void #
```

### 5.9 `AWAIT`

`AWAIT` is a monadic operator identified for every `FUT M` operand, yielding `M`. It waits for completion if necessary, returns the memoised value, or **propagates** the recorded failure (§5.11.3). Repeated awaiting yields the same value or the same failure. There is no implicit awaiting coercion (§2.13.4) and no enquiry of completion state: a `BOOL` “is it done yet?” would be a timing observation and has no place in the deterministic subset.

> **Future dependency invariant.** An asynchronous body begins with completed captures. Every captured pure closure or pure operation has a fully frozen environment, and every recursive closure group has been frozen before exposure.
>
> Creating a new future does not insert its handle into an already-existing computation’s captured environment. A computation can obtain future values only from its frozen inputs, deterministic results derived from those inputs, or computations it creates under the same rules.
>
> Recursive pure routine groups may contain routine-to-routine links. They shall not contain unresolved external value slots through which a future handle can later be inserted.
>
> The absence of await cycles is an obligation of the capture-and-construction semantics, including transitive dependencies through closures and returned values. It shall not be justified solely by comparing the creation times of futures directly mentioned in an `AWAIT`.
>
> Ordinary recursion and divergence remain possible; neither is an await cycle.

The earlier problematic pattern is now rejected before execution:

```algol68
PURE PROC force = INT: AWAIT f;       # E-PURE-2: f is not ready #
FUT INT f = ASYNC (force);
```

Likewise, a directly forward-captured future is rejected under `E-CAP-5`; its validity cannot depend on whether its body happens to start late.


### 5.10 Publication and visibility

A task’s private writes are never published as shared writes; only its completed shareable result is. Publication requires both shareability and the applicable scope checks; physical environment retention is insufficient. The runtime synchronises completion so that observing completion (by join or `AWAIT`) makes the entire result representation visible (release/acquire or stronger; §4.4.3 happens-before). A future that is never awaited has no language-visible effect; its failure is retained but not reported merely because the task completed (§8.6).

### 5.11 Failures

#### 5.11.1 Failure outcome

A **failure outcome** is a runtime object, not a language value: it has no mode, cannot be stored, compared or caught by source code, and is not a transput event. It consists of:

* a **failure class** from the fixed manifest enumeration (§0.7; e.g. `bounds`, `scope`, `integral overflow`, `real exception`, `division by zero`, `nil dereference`, `undefined value`, `loop step`, `deadlock`, `event not mended`, `resource exhaustion`, `implementation`);
* the **origin position** (source position of the failing construct);
* the **origin task path** (§8.8);
* a **propagation trace** of `AWAIT` positions (§5.11.3);
* an implementation message.

Two failure outcomes are **equivalent** if class, origin position and origin task path coincide. All determinism claims about failures are modulo this equivalence; messages and traces are informative.

#### 5.11.2 Selection and deterministic cancellation in `DPAR` and `DPAR FOR`

Children are numbered 1…*n* by source position (`DPAR`) or iteration ordinal (`DPAR FOR`). Let *k* be the least index whose child fails, if any.

1. If no child fails, the clause yields its result when all children have completed.
2. If child *k* fails, the clause fails with child *k*’s failure outcome, **after** children 1…*k*−1 have terminated (each succeeds, or a lower-indexed failure takes precedence and becomes the new *k*).
3. Once the outcome is fixed—child *k* has failed and all children with index < *k* have terminated—children with index > *k* **may be cancelled** (§8.6). Cancellation is unobservable: a cancelled child has no effects and its outcome is never consulted.
4. Nested failures are ordered by logical task path.

Completion timing never selects the diagnostic. A diverging child with index < *k* prevents completion; a diverging child with index > *k* does not. Implementations that do not cancel are conforming but shall still select by index.

```algol68
[] INT a = (1, 2, 3); INT k := 0;
[] INT r = DPAR (1 % k, a [4], 7)     # child 1: division by zero; child 2: bounds. #
                                     # The clause fails with child 1's outcome; child 3 may be cancelled. #
```

#### 5.11.3 Propagation through `AWAIT`

`AWAIT f` on a failed future fails the awaiting task **at the await point** with a failure outcome equivalent to the recorded one, with the await position appended to its propagation trace. No source-level handling exists; this is the Report’s model of an erroneous elaboration, not an exception facility. If the awaiting task is a deterministic child, §5.11.2 applies with this outcome as the child’s failure. If it is Report code, §8.8 applies.

#### 5.11.4 Deterministic output

For deterministic output, bodies construct values (typically strings) and the parent performs transput in explicit serial order:

```algol68
[] STRING lines = DPAR FOR p TO parts DO render (p) OD;
FOR p TO UPB lines DO print ((lines [p], newline)) OD
```

### 5.12 Deterministic primitive set and floating-point policy

#### 5.12.1 Eligible Standard Environment operations

Calls and operators inside deterministic bodies and `PURE` routine texts are restricted to `PURE PROC`/`PURE OP` declarations and the following Standard Environment facilities, which PA/68 implements deterministically:

|Group|Eligible|
|-|-|
|Environment enquiries (RR 10.2.1)|all (`max int`, `small real`, `int lengths`, `max abs char`, `flip`, `flop`, `null character`, `blank`, `errorchar`, widths, lengths, shorths, …)|
|Arithmetic (RR 10.2.3)|`+ − * / % %* ** <  <=  =  /=  >=  >  ABS SIGN ODD ENTIER ROUND LENG SHORTEN` for all sizes; `COMPL` operations `RE IM CONJ ARG I +*`; `BOOL` `AND OR NOT`; `BITS` `AND OR NOT ELEM SHL SHR BIN ABS`; `BYTES` operations; `CHAR` `ABS REPR`; string comparison and concatenation; `LWB UPB` (and dimensioned forms)|
|Operations combined with assignations (RR 10.2.3.11)|`+:= −:= *:= /:= %:= %*:= +=:` …, whose destination is necessarily a private name (§5.4)|
|Standard mathematical functions (RR 10.2.3.12)|`sqrt exp ln cos arccos sin arcsin tan arctan` and `long`/`short` variants; `pi` constants|
|Conversions (RR 10.3.2.1)|`whole`, `fixed`, `float`, `char in string` (its `REF INT` argument is a private name)|

**Ineligible:** all transput (RR 10.3), `random` and `last random` (RR 10.5.1; they use shared state—an extension library supplies a value-returning seeded generator), `UP DOWN LEVEL`, the standard files and channels, and anything with a `FORMAT` operand. The complete classification is maintained in §9.3. Beyond calls, the identifier of an eligible routine is qualified by its position where a `PURE PROC` mode with the routine’s own parameter and result modes is required (§6.3).

#### 5.12.2 Other sources of nondeterminism excluded by construction

Ordinary collateral clauses inside deterministic bodies are elaborated in the selected serial order (§4.1) unless proven independent. Storage generated inside deterministic bodies shall be initialised to a documented fixed pattern or its undefined use detected, so that Report-undefined use of uninitialised values cannot introduce schedule dependence (such programs remain category 4). Identity relations on private names are deterministic because the task’s allocation sequence is.

#### 5.12.3 Floating-point policy

1. **Formats.** `REAL` is an IEEE 754 binary format declared in the manifest (default binary64); `SHORT REAL` and the `LONG` family are declared formats or documented fixed-algorithm software formats.
2. **Rounding.** Round-to-nearest-even throughout; no runtime rounding-mode changes.
3. **No value-changing rewrites.** No contraction into fused multiply-add, no reassociation, distribution or commutation that changes results, no excess intermediate precision, no flush-to-zero; subnormals are preserved. A library may export an explicit fused operation. An integral operand that an operator of the standard prelude widens enters the operation with the precision of the real mode of its size and no more, except where §9.1 takes it at its exact value.
4. **Elementary functions.** `sqrt` is correctly rounded. Every other RR 10.2.3.12 function has a single documented implementation that yields identical bits in reference, AOT, JIT, scalar and SIMD execution; correctly rounded implementations are recommended.
5. **Conversions.** Widening, `ENTIER`, `ROUND`, denotations, `whole`, `fixed`, `float` are deterministic and correctly rounded where rounding is defined. §9.1 says at which sizes an operator of the standard prelude widens an integral operand and at which it takes the operand at its exact value.
6. **Exceptions.** Integral overflow is a failure of class `integral overflow`. For real overflow, invalid operation and division by zero, the manifest selects `trap` (failure of class `real exception`; default) or `ieee` (propagate infinities and NaNs with IEEE comparison semantics). Either selection is deterministic and applies identically in all execution modes.
7. **SIMD and chunking.** Elementwise operations yield lane results identical to scalar results. Any reduction or scan offered by §9.4 uses a documented fixed association tree whose shape depends only on the operand bounds—never on worker count, chunk size or timing. Such tree parameters are semantic parameters fixed per library version.
8. **Validation.** §10.9 requires bitwise agreement of deterministic results across worker counts, scheduler seeds, reference/AOT/JIT, and optimisation levels.

### 5.13 Determinism theorem obligation

For eligible deterministic tasks, given the same shareable inputs, the same implementation parameters (manifest, floating-point policy, library versions), and no resource-exhaustion event, the implementation shall produce the same result or an equivalent failure outcome (§5.11.1) independently of scheduling, worker count and cancellation decisions. The proof rests on the isolation lemma (§5.4), mode-based shareability (§5.2), the deterministic primitive set and policies (§5.12), and index-based failure selection (§5.11)—not on detection and replay of conflicts.

### 5.14 Optional dynamic isolation

An implementation may offer a recorded mode in which specified conditions that are rejected statically are instead checked at runtime, failing deterministically with class `isolation` when violated. Permitted candidates: capture of a `UNION` whose static mode has a non-shareable constituent, checked against the dynamic constituent; call of an unqualified routine value carrying a runtime purity mark established at its creation. The set of dynamically checked conditions shall be documented; everything else remains static. This mode never relaxes the isolation lemma.

---

## 6. Effects, purity, and optimization

### 6.1 Effect classes

|Class|Meaning|
|-|-|
|immutable read|reads shareable data|
|argument-reachable read / write|reads or modifies storage reachable from the routine’s own parameters|
|private write|modifies storage generated during the current task or routine elaboration|
|shared read / write|observes or modifies storage reachable otherwise (captured names, globals)|
|transput|files, channels, external streams|
|synchronization|`UP`, `DOWN`, `LEVEL`, `PAR`, task joins, awaits|
|control transfer|nonlocal exit from the local evaluation context|
|failure|may produce a failure outcome|
|blocking|may wait or fail to terminate|

Implementations may refine these classes.

### 6.2 The `PURE` contract **[EXT]**

A pure routine text is a routine text qualified by a local strong position of a `PURE PROC` mode, or the routine text of a `PURE OP` declaration.

Qualification is a property of routine texts and their checked contracts, and of the eligible routines of the Standard Environment, which have the contract by their classification (§9.3) and whose identifiers §6.3 qualifies by their position. It is never an inverse coercion from an unqualified routine value.

**A routine text that is rowed.** What is rowed is a strong coercee (RR 6.6.1.a). Where a row of a `PURE PROC` mode is required and a single unit is rowed to it, in one step or in several, the unit therefore stands in a local strong position of that `PURE PROC` mode, the mode of the elements. A routine text there is a pure routine text, as each unit of a row display is: in `[] PURE PROC (REAL) REAL fs = (REAL x) REAL: x * x` the text is qualified, and `fs` is a row of one pure routine. An unqualified routine value there is `E-MODE-3`, as it is where the mode of the elements itself is required. What is united is a meek coercee (RR 6.4.1.a), so that a position which requires a union qualifies nothing, as before (§6.3).

**A routine text in a balanced clause.** Where the alternatives of a balanced clause determine the mode, in a position that is not strong (§2.6), a routine text among them may stand in a strong position of a `PURE PROC` mode that balancing supplies, another alternative supplying that mode as the determining yield. The text is qualified there only where no complete permitted derivation exists in which it is taken as it stands, as an unqualified routine text (§2.13.4.1). The fourth condition of §6.3 says the same of an identifier. With the two operators `WHICH` of §6.3 and `g` a `PURE PROC (REAL) REAL`, `WHICH (choose | g | (REAL x) REAL: x)` therefore applies the operator with the `PROC (REAL) REAL` operand: the text supplies that mode at firm strength and `g` relaxes (§2.13.5). The text is then no pure routine text, and its body is not held to the contract of §6.2.1. Where the operator with the `PURE PROC (REAL) REAL` operand is the only one declared, `g` supplies the determining yield, the text is qualified in the strong position that balancing supplies, and its body is checked as that of every pure routine text is.

#### 6.2.1 Permitted dependencies and effects

The routine shall:

1. have only permitted shareable free value dependencies, eligible primitive dependencies, and internal recursive-group dependencies;
2. apply no free identifier whose mode is `REF …`;
3. satisfy the applicable prohibitions of §5.3.4;
4. write only to private storage or storage reachable from its parameters;
5. call only qualified pure routine values or eligible primitives.

Parameter and result modes remain unrestricted. A pure routine may accept reference parameters and return names where the Report’s scope rules permit. The deterministic-task boundary separately requires a shareable result.

A free variable remains prohibited even when the routine text applies `SNAPSHOT` to it:

```algol68
INT counter := 0;
PURE PROC bad = INT: SNAPSHOT counter;     # E-PURE-1 #
```

The snapshot must be made outside the routine text:

```algol68
INT counter := 0;
INT saved = SNAPSHOT counter;
PURE PROC peek = INT: saved;
counter := 1;
INT answer = peek;                        # 0 #
```

There is no implicit dereferencing of free variables when a pure routine is created.

#### 6.2.2 Closure creation

Elaborating a pure routine text creates a routine value with a **frozen environment**.

Its external free value dependencies shall be ready at closure creation. Their values are captured then, without executing the routine body. A runtime may share immutable representations instead of physically copying them.

After creation, applied occurrences of those dependencies obtain the frozen values. They shall not consult live enclosing binding slots that can subsequently become initialized, rebound, or otherwise supply different values.

External `PURE OP` dependencies are subject to the same rule. Primitive dependencies are statically bound under §5.12.

An external dependency whose readiness cannot be established is rejected with `E-PURE-2`.

The prohibition includes dependencies reached through the closure environment; it is not limited to the identifiers applied directly by the eventual caller.

#### 6.2.3 Recursive closure groups

Self-recursion and specified mutual recursion are supported through private **recursive closure groups**.

A multi-member group consists of the pure routine-text definitions in **one qualifying identity-declaration defining list**. Every member shall be directly initialized by a pure routine text. The declaration shall not mix group members with non-routine initializers.

A directly declared pure routine may form a singleton self-recursive group. A `PURE OP` routine text may likewise form a singleton self-recursive group.

The group is not inferred across semicolon-separated declarations, separate ranges, imports, or separate compilation units. Merely contiguous declarations do not form a group.

For example:

```algol68
PURE PROC (INT) BOOL
  even = (INT n) BOOL:
    IF n = 0 THEN TRUE ELSE odd (n - 1) FI,
  odd = (INT n) BOOL:
    IF n = 0 THEN FALSE ELSE even (n - 1) FI;
```

For nonnegative arguments, this supplies the usual mutually recursive parity routines.

Group elaboration proceeds as follows:

1. Verify that every external value dependency is ready before the group begins.
2. Allocate private routine records and internal group-link slots.
3. Capture the external shareable values.
4. Establish the internal routine links exactly once.
5. Freeze the complete group.
6. Make the members available through their defining bindings.

No member may be called, captured by another computation, returned, or otherwise published before the whole group is frozen.

Internal slots are runtime construction machinery. They are not names available to source code, and they never contain unresolved external dependencies after publication.

These rules do not hoist a declaration, execute a routine body during group construction, or change the semantics of ordinary Report routine declarations.

An attempted recursive dependency outside a permitted group is rejected with `E-PURE-3` unless the dependency is an already-ready external value.

#### 6.2.4 Scope, heritage and relaxing

Freezing preserves value dependencies; it does not grant new scope permission.

A pure routine retains the semantic scope determined by the Report’s necessary-environ rules, with its group bindings accounted for. Implementations may detach or copy the physical environment, but shall preserve the required environment identity and ancestry for scope checks.

Relaxing a pure routine to an unqualified routine:

- preserves the same frozen environment;
- preserves its semantic scope;
- does not reconnect it to live enclosing bindings;
- does not authorize an escape previously forbidden.

Loss of a mode qualifier is not loss of the routine’s runtime scope obligations.

### 6.3 Qualification checking and contracts

Pure routine bodies are checked against declared parameter and result modes. Recursive group members are checked against their declared qualified modes; qualification does not require inferring a purity fixed point.

This does not eliminate the separate checks for:

- external dependency readiness;
- valid group formation;
- complete freezing before publication;
- reference-distinguished operator families;
- Report scope conditions.

The implementation shall document its syntax-directed readiness judgment. It may conservatively reject extension closures whose readiness depends on a calling context it cannot establish. It shall not reject ordinary Report closures on that basis.

Imported interfaces shall describe:

- qualified modes and pure-operation contracts;
- initialization prerequisites and when exported values become ready;
- whether exported pure closures are fully frozen;
- the profile, which is the extended profile for every module (§0.3);
- verified or trusted contract status.

An imported purity mark does not waive initialization or scope requirements.

Eligible primitive applications do not imply a general coercion from a primitive’s unqualified Report routine mode into `PURE PROC`. Higher-order use requiring a qualified routine is written with the identifier of the routine where the rule below qualifies it, and with a checked pure wrapper otherwise.

**Standard routines qualified by their position.** An **eligible standard routine** is a routine that the Standard Environment declares with an identifier, as `sqrt` and `whole` are, and that is eligible under §5.12.1; the classification of §9.3 is the complete list. An applied identifier is qualified by its position, as a routine text is, where all of the following hold:

1. **The routine.** The identifier identifies (RR 7.2.2.b) the defining identifier of an eligible standard routine in the Standard Environment.
2. **The position.** The identifier stands where a routine text in its place would be qualified by its position (§6.2).
3. **The modes.** The mode that the position requires is the mode of the routine with `PURE` before it: for a routine of mode `PROC P R` it is `PURE PROC P R`, with the parameter modes and the result mode of the routine itself. Modes are compared by equivalence (§2.13.1), not by spelling.
4. **Nothing else fits.** No complete permitted derivation exists in which the identifier has the mode of its declaration (§2.13.4.1).

The identifier then yields the routine that it identifies, as a value of the required `PURE PROC` mode. This is qualification by position and no coercion (§2.13.4): nothing is inserted, no routine text is elaborated, and no new routine is made. No text is checked against the contract of §6.2. The routine has that contract by its classification, and the rule reaches no routine that is not classified as eligible. The value depends on no binding of the program, so that there is nothing to capture and no readiness to establish (§6.2.2), and its scope is that of the routine (§6.2.4). It is relaxed as every `PURE PROC` value is.

```algol68
PURE PROC map = ([] REAL a, PURE PROC (REAL) REAL f) [] REAL:
  DPAR FOR i FROM LWB a TO UPB a DO f (a [i]) OD;
[] REAL xs = (1.0, 4.0, 9.0);

[] REAL roots = map (xs, sqrt);                     # qualified: an actual parameter #
PURE PROC (REAL) REAL f = sqrt;                     # qualified: the source of an identity declaration #
PURE PROC (REAL) REAL v := sin;                     # qualified: the source of a variable declaration #
v := cos;                                           # qualified: the source of an assignation #
[] PURE PROC (REAL) REAL fs = (sqrt, exp, ln);      # qualified: the units of a row display #
[] PURE PROC (REAL) REAL one = sqrt;                # qualified: a unit that is rowed #
PROC root = PURE PROC (REAL) REAL: sqrt;            # qualified: the unit of a routine text, its result #
[] REAL same = map (xs, (REAL x) REAL: sqrt (x));   # the wrapper that was needed before; it serves as it did #
```

**A unit that is rowed.** The position of a unit that is rowed is that of the strong coercee of the rowing, and the mode that it requires is the mode of the elements (§6.2; RR 6.6.1.a). In `[] PURE PROC (REAL) REAL one = sqrt` the second condition therefore holds, the third compares `PURE PROC (REAL) REAL` with the mode of `sqrt`, and `one` is a row of one qualified routine. After `PROC (REAL) REAL s = sqrt`, `s` is `E-MODE-3` there, as it is where a `PURE PROC (REAL) REAL` itself is required.

**What the rule leaves alone.** A standard routine keeps the mode that the Report gives it: `sqrt` is a `PROC (REAL) REAL`, and its identifier has that mode wherever the four conditions do not all hold. In particular:

- A call is elaborated as before and is eligible as before (§5.12.1). The primary of a call is a meek position and qualifies nothing.
- An operand is a firm position. Operator identification, firm relatedness and balancing are as they were (§2.13.5), and an operator with a `PROC (REAL) REAL` operand takes `sqrt` as it did.
- A position that requires a union is no position of a `PURE PROC` mode, because what is united is a meek coercee (RR 6.4.1.a): a routine text there is not qualified, and neither is the identifier. In a union that has both `PURE PROC (REAL) REAL` and `PROC (REAL) REAL`, `sqrt` is united as the `PROC` that it is; where a union has the `PURE PROC` mode alone, it is rejected, as a routine text is.
- Only the identifier of the routine is concerned, never a value. After `PROC (REAL) REAL s = sqrt`, `s` is an unqualified routine value like any other (§5.3.1), and `E-MODE-3` where a `PURE PROC` is required.
- A routine that is not eligible is not concerned: `random` and the transput routines are `E-MODE-3` there.
- An identifier that the program declares identifies the program’s declaration (RR 7.2.2.b), also where it is spelled as an identifier of the Standard Environment is. A routine `sqrt` of the program’s own is qualified by nothing.
- The source of a `PURE OP` declaration, and of an identity declaration that begins with `PURE PROC` alone, is a routine text, as the Report’s syntax has it for `OP` and `PROC` (RR 4.4.1.d, 4.5.1.c; §1.6). The rule does not change that.

```algol68
PROC (REAL) REAL s = sqrt;                          # as before: s is an unqualified routine value #
PURE PROC (REAL) REAL g = s;                        # E-MODE-3: s identifies no standard routine #
PURE PROC REAL q = random;                          # E-MODE-3: random is not eligible (§5.12.1) #
BEGIN
  PROC sqrt = (REAL x) REAL: x / 2.0;               # the program's own sqrt #
  PURE PROC (REAL) REAL h = sqrt;                   # E-MODE-3: sqrt identifies that declaration #
  SKIP
END;
UNION (PURE PROC (REAL) REAL, PROC (REAL) REAL) u = sqrt;   # as before: u contains the PROC constituent #
UNION (PURE PROC (REAL) REAL, INT) w = sqrt;        # rejected as before: no position of a PURE PROC mode #
OP APPLY = (PROC (REAL) REAL p) REAL: p (2.0);
REAL y = APPLY sqrt;                                # as before: the operand is firm, and sqrt is a PROC (REAL) REAL #
```

**The same modes.** The third condition is stricter than the wrapper. A wrapper is a routine text with parameters of its own, and its call of the routine coerces them: `(INT x, width) STRING: whole (x, width)` serves where a `PURE PROC (INT, INT) STRING` is required, because the call unites `x` to the `NUMBER` that `whole` takes (RR 10.3.2.1.a, b). The identifier `whole` is qualified for `PURE PROC (NUMBER, INT) STRING` alone. Where a `PURE PROC (INT, INT) STRING` is required it is rejected with `E-MODE-3`, and the wrapper is written as before. Nothing is coerced in the parameters or in the result of a routine to make two routine modes agree, as nothing is in the Report.

```algol68
PURE PROC (NUMBER, INT) STRING wn = whole;          # qualified: the modes of whole itself #
PURE PROC (INT, INT) STRING wi = whole;             # E-MODE-3: whole takes a NUMBER, not an INT #
PURE PROC (INT, INT) STRING ww = (INT x, width) STRING: whole (x, width);   # the wrapper: x is united in the call #
```

`NUMBER` stands here for the union that RR 10.3.2.1.a declares. The Report gives a program no indication for it (RR 10.1.3, Step 2); a program writes the union, an indication of its own for it, or one that the implementation provides, and since modes are compared by equivalence (RR 7.3), each of these serves.

**Where the fourth condition decides.** Where the context fixes the required mode, as for an actual parameter, a source, a unit of a display, the unit of a routine text and the clause of a cast, the identifier in the mode of its declaration has no derivation into a `PURE PROC` mode, because nothing coerces into one: the fourth condition then holds whenever the first three do. It decides where the alternatives of a balanced clause determine the mode, in a position that is not strong (§2.6). There a derivation may exist in which the identifier supplies its unqualified mode and a `PURE PROC` alternative relaxes (§2.13.5), and a program that was accepted on that derivation keeps it:

```algol68
PURE PROC (REAL) REAL g = (REAL x) REAL: x * x;
OP WHICH = (PROC (REAL) REAL f) INT: 1;
OP WHICH = (PURE PROC (REAL) REAL f) INT: 2;
INT i = WHICH (choose | g | sqrt);    # 1, as before: sqrt supplies PROC (REAL) REAL at firm strength, and g relaxes #
```

Without the first declaration of `WHICH` no derivation exists in which `sqrt` has the mode of its declaration. `sqrt` is then qualified in the strong position that balancing supplies, `g` supplies the determining yield, and `i` is 2. Where both are declared, the second is reached through an identity declaration: after `PURE PROC (REAL) REAL r = sqrt`, `WHICH r` is 2. §2.13.4.1 has the same rule for a routine text in the place of `sqrt`, and says how a formula is decided of which both operands are such clauses.

**Why the routines themselves stay unqualified.** Declaring the eligible routines with `PURE PROC` modes in the Standard Environment would serve the same calls, since a `PURE PROC` relaxes wherever a `PROC` is required. But relaxing is admitted in strong positions only (§2.13.4), and an operand is firm: an operator with a `PROC (REAL) REAL` operand accepts `sqrt` today and would cease to. Such an operator may stand in a Report-defined program (§0.4), and the Report profile has no `PURE PROC` mode to give to `sqrt` (§2.13). The rule therefore leaves the mode of the routine alone and qualifies by position, as for a routine text.

**Relation to the Report.** A Report-profile program contains no `PURE PROC` mode and therefore no qualifying position. Its modes, coercions and identification are untouched (§2.13), and the rule is neither a selected alternative nor a documented departure under §0.4. In the extended profile the rule accepts only what was rejected, in most places with `E-MODE-3`. By the fourth condition no construct that had a derivation obtains another one, so that no program that was accepted changes its meaning.


### 6.4 Purity does not imply totality

A pure computation may fail or diverge. Purity alone does not justify hoisting out of a conditional, evaluating before an earlier potentially failing operation, deleting an evaluation whose termination is required, or exposing a failure from unused speculative work. The optimizer tracks the additional conditions.

### 6.5 Parallelization eligibility

The compiler may parallelise or reorder an operation when it establishes both independence or isolation of effects and preservation of control, failure and termination behavior. Where proof is unavailable it retains the correct strategy (§0.6). Diagnostic reports should explain why a candidate was not transformed.

---

## 7. Compiler architecture

### 7.1 Pipeline

|Stage|Responsibility|
|-|-|
|Source normalization|stropping regime and representation|
|Lexer and parser|Report syntax; extension syntax when enabled|
|Identification|declarations, scopes, bindings, operator candidates (iterated with mode analysis, §1.4)|
|Mode analysis|Report mode rules, qualified modes, contextual construction|
|Coercion insertion|explicit coercion derivations including relaxing|
|Scope analysis|static proofs and required dynamic checks|
|Effect and eligibility analysis|sharing, capture rules, purity, control effects, §5 checks, binding-readiness and recursive-group validation|
|Semantic lowering|names, values, calls, rows, formats, tasks, futures|
|Typed IR|explicit operations and verified invariants|
|Optimization|semantics-preserving transformations only|
|Code generation|native or other executable representation; memory-model obligations|
|Runtime integration|GC metadata, scheduling, transput, diagnostics|

Every stage preserves source attribution.

### 7.2 Reference implementation

The project maintains an executable semantic reference prioritising inspectability: explicit coercion evaluation, name and row semantics, dynamic scope checks, controlled scheduling, Report synchronization, deterministic extension behavior, and the SC-IA memory model (it may interleave inseparable actions under a controllable scheduler). A source-order evaluator alone is not an oracle for programs requiring concurrent progress.

### 7.3 Intermediate representation

The IR represents values and names distinctly; calls and explicit coercions; semantic storage accesses with their sharing classification (§4.4.4); descriptors and sublocation references; scope checks; effects; task creation, join and cancellation points; future creation, completion and awaiting; transput and synchronization; failure and nonlocal control. IR verification rejects transformations violating declared invariants. Representing frozen capture slots, the construction and freezing of recursive closure groups, and the fixed scope obligations of futures explicitly suffices for this verification.

### 7.4 AOT and JIT

AOT and JIT share semantic rules, runtime ABI and floating-point policy. They need not share optimization passes but shall agree on defined source behavior bit for bit where §5.12 applies. The JIT shall not bypass scope, effect, eligibility or profile checks.

### 7.5 Backend obligations

No backend optimization flag shall silently invalidate the Report compatibility contract or the memory model; options that change guarantees (§4.4.5, §5.14) are explicit, recorded in artifacts, and reported by the toolchain.

---

## 8. Runtime system

### 8.1 Tasks and scheduling

The runtime may use work stealing over operating-system worker threads; logical tasks may be stackful or stackless continuations, fibers, or equivalents. Worker count and scheduling seed never affect deterministic extension results or uniquely determined Report behavior. PA/68 code is elaborated only on threads of the runtime: a call that foreign code makes into the program from any other thread is elaborated as a logical task of its own while that thread waits (Companion F §4.5).

### 8.2 Blocking and progress

A waiting logical task shall not occupy a worker when that could prevent runnable tasks from progressing. The runtime handles semaphore waits, joins, future waits and blocking transput; one-worker configurations remain capable of executing programs whose logical tasks require cooperative progress (Report `PAR` with semaphores; nested futures). A worker that awaits a not-yet-started future may execute it inline; a worker that awaits a running future suspends the awaiting logical task. External blocking operations may use dedicated I/O mechanisms or helper threads.

### 8.3 Memory management

Precise reclamation for all managed objects; the collector may be moving or nonmoving provided names and interior references retain their semantics. GC correctness is independent of source-level scope rules.

### 8.4 Root inventory

Roots include globals and runtime tables; executing, suspended and cancelled-but-not-yet-reclaimed tasks; queued continuations; future objects and running future computations; closure environments; transput and synchronization structures; compiler temporaries; native interface handles. Heap references in stack-resident objects are enumerated. “Stack allocated” does not mean “invisible to the collector”.

### 8.5 Interior names and row storage

Names into rows and structures remain valid for the duration the language requires. The representation documents interaction with collector movement, row copying, flexible-row reshaping (descriptor replacement per §3.3 and transient-name restrictions per §2.2), and storage retention. Raw interior pointers require a complete rooting and relocation strategy.

### 8.6 Future state and cancellation

A future is a synchronised state machine: *pending*, *running*, *completed with value*, *completed with failure*, *cancelled*. The completed outcome is immutable. Scheduler-local state is never language-visible. Cancellation occurs only (a) under §5.11.2, (b) when a future is unreachable from any root other than its own computation—its result can never be observed, so the computation may be stopped at a cancellation point and reclaimed—and (c) at program termination (§8.9). Cancellation points are inserted at task boundaries, loop back-edges and calls; a cancelled task performs no further actions, and its nested futures become unreachable in turn.

### 8.7 Resource limits

The implementation documents limits on stack, heap, task count, numerical ranges, files and channels. Exhaustion produces a controlled diagnostic of class `resource exhaustion` where practicable and is excluded from schedule-independence guarantees unless a stronger policy is documented.

### 8.8 Diagnostics, failure outcomes, and erroneous execution

Diagnostics include source attribution and, where relevant, the **logical task path**: the sequence of (construct position, child index) pairs from the user task to the failing task, with `DPAR FOR` children identified by iteration ordinal and `ASYNC` tasks by creation position. Failure outcomes have the structure of §5.11.1 in all contexts.

A failure outcome that reaches Report code (directly, through a Report `PAR` constituent, or via `AWAIT`) is a **program failure**: the runtime terminates all logical tasks (§4.3), attempts to complete pending output on the standard files so that already-written output is not lost, emits the diagnostic, and ends the program. A program has at most one program failure: where failure outcomes reach Report code in several `PAR` constituents, §4.3 determines which one it is, and the others are discarded. A failure that arises in a routine which foreign code has called back reaches Report code when the foreign call returns, or at once where the routine is elaborated as a logical task of its own (Companion F §5.6, §4.5). This is PA/68’s documented policy for erroneous elaboration; it is not a source-level exception facility. Failures shall never leave worker threads accessing reclaimed task storage. Report transput events remain distinct from failures, with the two exceptions that §3.8 specifies: an event that its routine reports as mended and that recurs with nothing changed, and a format that begins again after `FALSE` and comes to its end for the same value with nothing changed, are failures of class `event not mended`.

### 8.9 Program termination

When the user task’s particular postlude completes (or on program failure), the runtime enters shutdown: no new tasks start; running or pending extension tasks are cancelled at their next cancellation point or abandoned; their outcomes—including retained failures—are discarded and are not program failures (an implementation may list abandoned failures on a diagnostic channel); the runtime waits only a bounded time for workers to reach a safe point; Report parallel-clause constituents have by then completed or been terminated, except a constituent inside a call of foreign code, for which a program failure and a jump to `stop` do not wait (§4.3). Unobserved futures never keep the program alive.

---

## 9. Standard Environment

### 9.1 Completeness

The Standard Environment is implemented against an explicit checklist derived from RR 10, covering environment enquiries; standard modes and operators including all `LONG`/`SHORT` sizes declared in the manifest; characters, strings, bits and bytes; row operations; operations combined with assignations; mathematical constants and functions; synchronization; channels, files, formatless, formatted and binary transput, events and straightening; the system prelude and task list; the particular preludes and postludes.

**Operators that widen an integral operand.** The Report defines some operators of the standard prelude by widening an integral operand to the real mode of its own size and applying the operator for two reals, or for two complex numbers, of that size:

- the quotient of two integers (RR 10.2.3.3.o);
- `+`, `-`, `*`, `/` and the six comparisons with a real and an integral operand (RR 10.2.3.5.a to d);
- `+`, `-`, `*`, `/`, `=` and `/=` with a complex and an integral operand (RR 10.2.3.7.p, r, u, w);
- the assigning operators whose left operand is a name of a real or of a complex number and whose right operand is integral (RR 10.2.3.11.n, o).

For these definitions the Report assumes that each integer of a given size is widenable to “a real number close to it and of that same size” (RR 2.1.3.1.e). Whether that holds at a size depends on the formats the manifest declares (§5.12.3(1)), and the rule for these operators follows it. In what follows `L REAL` is the real mode of the size of the operands and `L max real` its largest value.

**Total widening.** Widening is **total** at a size when no integer of that size, rounded to `L REAL` (§5.12.3(5)), exceeds `L max real` in magnitude. Every integer of the size then has a real of the size close to it, though not every integer need be a value of `L REAL`. The manifest states for each size whether widening is total. With the formats of the manifest in force (`spec/manifest.md` §2) it is total at `SHORT`, at the plain size and at `LONG`. It is not total at `SHORT SHORT`, where the integers have 16 bits and the values of the real format end at 448, nor at `SHORT SHORT SHORT`, where the integers have 8 bits and the values of the real format end at 6.

1. **Where widening is total, the Report’s definitions apply as written.** The integral operand is widened to `L REAL`, correctly rounded (§5.12.3(5)), and the operator is the one for two reals or for two complex numbers of that size. The integer shall not enter the operation with more precision than `L REAL` has, whatever format an engine computes in: that is excess intermediate precision (§5.12.3(3)). For a real `x` and an integer `k` of such a size, `x + k` yields what `x + L REAL (k)` yields, and `x = k` what `x = L REAL (k)` yields.
2. **Where widening is not total, the integral operand is taken at its exact value.**
   - *Arithmetic with a real.* `+`, `-`, `*` and `/` with a real and an integral operand, and `/` with two integral operands, yield the value of `L REAL` nearest, ties to even (§5.12.3(2)), to the result that the operation has in exact arithmetic for the value of the real operand and the exact values of the integral ones. A real overflow is judged on this result and a division by zero on the divisor (§5.12.3(6)); an integral operand beyond `L max real` is by itself no failure.
   - *Arithmetic with a complex number.* The integral operand stands in the operator for two complex numbers (RR 10.2.3.7.h, j, l, m) as the complex number whose real part is its exact value and whose imaginary part is zero. That real part is not rounded to `L REAL`; the parts of the yield are rounded to `L REAL` as that operator rounds them.
   - *Comparisons.* `<`, `<=`, `=`, `/=`, `>=` and `>` with a real and an integral operand yield the truth value of that relation between the value of the real operand and the exact value of the integral one. `=` with a complex and an integral operand yields `TRUE` exactly when the real part equals the integer’s exact value and the imaginary part is zero, and `/=` yields the opposite. Such a comparison is no real overflow, whatever the integer.
   - *Assigning operators.* `a +:= k`, `a -:= k`, `a *:= k` and `a /:= k`, for a name `a` of a real or of a complex number and an integer `k`, assign to `a` what `a + k`, `a - k`, `a * k` and `a / k` yield by this rule, and yield `a`.

   In each of these a real operand that is an infinity or a NaN is treated as the operator for two reals treats it (§5.12.3(6)).

**What the rule leaves alone.** The widening coercion (RR 6.5) is unchanged at every size and in every strong position, the casts `L REAL (k)` and `L COMPL (k)` among them, and so are the operators that make a complex number of integers (RR 10.2.3.3.u, 10.2.3.5.e, f). Their yields are values of `L REAL`: the integer becomes the real of its size nearest to it (§5.12.3(5)), and an integer that this rounding takes beyond `L max real` is a real overflow (§5.12.3(6)). A program therefore obtains the Report’s definition at a size where widening is not total by writing the cast that the Report writes, as in `x + L REAL (k)` and `x = L REAL (k)`. The operators keep operands of one size and a result of that size, and no coercion changes a size (RR 6.5.1.a): the context of a formula has no part in how the formula is elaborated, and a computation in a longer format is written with `LENG` and `SHORTEN`. Exponentiation by an integer (RR 10.2.3.3.p, 10.2.3.5.g, 10.2.3.7.t) widens nothing, and an operator with a complex and a real operand (RR 10.2.3.7.q, s, v, x, 10.2.3.11.p) widens a real to a complex number, which is exact at every size; neither is concerned. Where every integral operand is itself a value of `L REAL`, parts 1 and 2 yield the same, so that no program whose integral operands of these operators are such values changes meaning at any size.

With the formats of the manifest in force, where `SHORT SHORT REAL` has four significant bits and ends at 448 and `SHORT REAL` is binary32:

```algol68
SHORT SHORT REAL x = SHORT SHORT 0.5, y = SHORT SHORT 448.0;
SHORT SHORT INT k = SHORT SHORT 17, m = SHORT SHORT 463, n = SHORT SHORT 1000;
SHORT SHORT REAL s = x + k;                      # 18: the sum 17.5, rounded once #
SHORT SHORT REAL t = x + SHORT SHORT REAL (k);   # 16: 17 widens to 16, and 16.5 is rounded to 16 #
BOOL e = y = m;                                  # FALSE #
BOOL f = y = SHORT SHORT REAL (m);               # TRUE: 463 widens to 448 #
BOOL l = x < n;                                  # TRUE, and no failure #
BOOL g = x < SHORT SHORT REAL (n);               # a real overflow: no value of the format is close to 1000 #
SHORT SHORT REAL q = n / SHORT SHORT 4;          # 256: the quotient 250, rounded once #
SHORT REAL u = SHORT 1.0 + SHORT 16777217;       # 16777216, by the Report's text: the integer widens to 16777216 #
BOOL h = SHORT 16777216.0 = SHORT 16777217;      # TRUE, likewise #
REAL v = 1.0 + 9007199254740993;                 # 9007199254740992, likewise: the integer widens to that #
```

**Why the size decides.** The Report expects widening to lose digits: it promises a real close to the integer, not equal to it, and with the formats of the manifest in force some integers of every size are not values of the real mode. Its definitions keep their meaning as long as a close real exists. The operation is then one of two reals and is defined for every operand, the compatibility obligation (§0.4) binds, and foreign code computes the same (C converts the integer of `float + int` to `float`); at the longest size, moreover, no longer format is at hand in which an integer could be taken exactly. Where widening is not total, most integers of the size have no close real. By the Report’s definitions `x < k` would there be a real overflow for most `k` and not a truth value, a sum would fail whose result is a value of the format, and one real would equal every integer that rounds to it. Taking the integer at its exact value keeps the meaning that the operators have at every size for the integers that are values of the real mode, and extends it to the other integers by the rule of IEEE 754, which defines an operation as its exact result rounded once to the format of the destination, whatever the formats of its operands (IEEE 754-2019, 5.1 and 5.4; see References). Arithmetic and comparison are taken together so that they agree: where `x - k` is within the format, it is positive exactly when `x > k`.

**Relation to the Report.** Part 1 is the Report’s own text. Part 2 stands to the Report in three ways, according to the integral operand:

- *The integer is a value of `L REAL`.* Part 2 yields what the Report defines.
- *The integer has no real of its size close to it*, that is, rounding takes it beyond `L max real`. The assumption of RR 2.1.3.1.e does not hold for it, the Report’s definition has no yield, and the situation is Report-undefined; part 2 is PA/68’s policy for it (§0.7).
- *The integer has a close real and does not equal it.* For the arithmetic operators the Report obtains the results of real arithmetic “in the sense of numerical analysis”, on numbers “which may deviate slightly from the given ones”, and leaves the deviation undefined (RR 2.1.3.1.e). The exact result rounded once is such a result, and PA/68 selects it: a **selected alternative** (§0.4). For the comparisons the Report’s definition has one yield, because the order of two reals of one size has “its usual mathematical meaning” (RR 2.1.3.1.e) and the widened integer is one real (§5.12.3(5)). Part 2 yields otherwise exactly where the other operand is that real (a complex operand: where its real part is that real and its imaginary part is zero): by the Report it equals the integer, and by part 2 it does not. This is a **documented departure** (§0.4), confined to the sizes at which widening is not total and recorded in the manifest.

### 9.2 Implementation language

Components may be written in PA/68, runtime primitives, or both. Being written in PA/68 exempts no component from its specified effects, synchronization or inseparability requirements. A transput routine does not become deterministic because its arguments can be evaluated in parallel.

### 9.3 Purity classification

The project maintains, as part of the extension environment, the classification of every Standard Environment routine and operator as eligible (§5.12.1) or ineligible, with the effect class justifying each ineligible entry. The classification is a traceability artifact and a test input. It is also the complete list of the routines whose identifiers §6.3 qualifies by their position.

### 9.4 Extension libraries

Extension libraries are introduced through the library prelude (§4.9) and the module facility (§4.10), separated from the Report environment. Candidates: elementwise row operations; scalar broadcasting; deterministic parallel algorithms (`map`, `reduce`, `scan`, sorting) built on `DPAR FOR` with fixed association trees (§5.12.3); seeded value-returning random generators; string-to-format parsing. Exported modes, qualifiers, effects, failure classes and tree parameters are documented. Libraries shall not add overloads that change Report-profile operator identification.

---

## 10. Conformance and validation

### 10.1 Conformance is semantic

Passing a finite test suite is necessary evidence, not the definition of equivalence. A conforming implementation satisfies the normative requirements of this specification and its pinned baseline.

### 10.2 Traceability matrix

Each significant requirement links to its RR or extension clause; compiler or runtime implementation; positive and negative tests; and unresolved issues. A release with known missing Report facilities is labelled incomplete; the compatibility matrix lists the corners most implementations omit (system task list, all declared precisions, dynamic replicators in formats, binary transput, straightening, transient-name restrictions, necessary-environ scopes).

### 10.3 Language tests

All usable Report examples; coercion-context matrices including hips; operator identification and balancing; recursive-mode equivalence and rejection (§2.3 cases); contextual displays and vacuums; reference identity and component aliasing; transient-name rejection; flexible rows and overlapping assignments; closures, recursion and necessary-environ scopes; execution-dependent scope checks; runtime-dependent formats; transput events; nonlocal control including termination of siblings; synchronization and progress.

The tests for transput events shall include, for each event to which the rule of §3.8 applies: a routine that mends the condition and returns `TRUE`, after which transput continues; a routine that returns `TRUE` having changed nothing, which yields a failure of class `event not mended` at the first test after its return, without a second call, and with equivalent failure outcomes (§5.11.1) in every configuration of §10.7; and a routine that returns `TRUE` many times in succession, each time after a change that leaves the condition standing, which is called every time. They shall also include a book that another agent extends before the routine returns, `on format end` returning `TRUE` without a new format, and each event that the Report does not test again. For the state of the file (§3.8) they shall include, for each part of it, a routine that changes that part alone, leaves the condition standing and returns `TRUE`, which is called again; and for each of the following a routine that does that alone and returns `TRUE`, which yields the failure at the first test: an event routine given to the file again, a terminator made again as it was, a mood of the file turned, a position moved and taken back, and characters read with the position taken back. For a format that begins again they shall include, each with a value waiting: a format that takes no value, with a routine that returns `FALSE` having changed nothing and with no routine given, which fail at the second end without a second call; a routine that returns `FALSE` many times, each time after a change of the file, which is called every time; a routine that reads, takes the position back and returns `FALSE`, which fails at the second end; a routine that gives the file a format that takes no value either and returns `FALSE`, which is called again; values that take no room in the book, each of which meets the end of the format anew; and a routine that ends in a jump, followed by a transput that meets the same end, for which the routine is called again.

The tests for `deadlock` shall include a program all of whose logical tasks are blocked while a durable callback exists, which waits and continues when foreign code calls it; the same program after the release of its last durable callback, which fails with `deadlock`; and a program without durable callbacks, whose outcome is unchanged. Companion F §10 lists the tests for the other rules on callbacks.

The tests for modules shall include, for the rule of §4.10 on labels and completers: a module whose prelude defines a label and one whose prelude contains a completer, each rejected with `E-SYN-54`; the same two for the postlude; and a module whose prelude and postlude contain closed clauses, loop clauses and routine texts that define labels, contain completers and jump to those labels, which is accepted and elaborated as the Report specifies.

The tests for the reserved words (§1.7) shall include: a program that declares them as mode indications, operators and priorities, accepted in the Report profile and rejected with `E-SYN-53` in the extended profile; and a module that declares one of them and publishes it, rejected with `E-SYN-53` in its own text both where it is compiled for itself and where it is compiled with a program that accesses it, whether or not any text applies the word.

The tests for the declarers of the qualified modes (§2.13.1) shall include: `FUT [] INT` accepted in an identity declaration, as a formal parameter, in a cast, after `REF`, in a generator, in a variable declaration and in a mode declaration; in each of those positions `FUT` followed by a declarer with bounds and by one with `FLEX`, directly and inside a structure, each rejected with `E-SYN-55`; a mode indication whose declaration has bounds with an observable effect, after `FUT`, which is accepted and whose bounds are not elaborated on that account; `FUT STRING` and `FUT [] CHAR` used as one mode in an identity declaration, in a call and in operator identification; a recursive mode with a flexible field and a `FUT` of itself; and for `PURE PROC`, parameter and result declarers with bounds or `FLEX`, diagnosed as in the unqualified `PROC` also where the `PURE PROC` follows `FUT`, and `PURE PROC (STRING) STRING` and `PURE PROC ([] CHAR) [] CHAR` used as one mode.

The tests for the operators that widen an integral operand (§9.1) shall include, at every size the manifest declares: each operator of RR 10.2.3.3.o, 10.2.3.5.a to d, 10.2.3.7.p, r, u, w and 10.2.3.11.n, o with integral operands that are values of the real mode of their size, with the yield of the operator for two reals or two complex numbers; at each size where widening is total, integral operands that are not such values, with the yield of the same formula in which the operand is widened by a cast, among them a sum and an equality that an integer taken exactly would decide otherwise; and at each size where widening is not total, a sum, a difference, a product and a quotient whose exact result rounded once differs from the result with the operand widened, a quotient of two integers likewise, the six comparisons of a real with an integer that widens to it and does not equal it, `=` and `/=` of a complex number with such an integer, every operator with an integral operand beyond `L max real` (an arithmetic result within the format, one beyond it, which is a real overflow, and a comparison, which is none), the assigning operators, and for each of these the same formula with the operand widened by a cast, which yields what the Report defines or is a real overflow. The yields shall be the same bits in every configuration of §10.7.

The tests for standard routines qualified by their position (§6.3) shall include, as accepted: `sqrt` where a `PURE PROC (REAL) REAL` is required, as an actual parameter, as the source of an identity declaration, of a variable declaration and of an assignation, as a unit of a row display and as the result of a routine, where a call of the value yields what a call of `sqrt` yields; `whole` where a `PURE PROC` mode with exactly its parameter and result modes is required; and `sqrt` so qualified inside a deterministic body and inside a pure routine text, without `E-CAP-1`. As rejected with `E-MODE-3`: `s` after `PROC (REAL) REAL s = sqrt`; `random`; a routine `sqrt` that the program declares itself; and `whole` where a `PURE PROC (INT, INT) STRING` is required, beside the wrapper, which is accepted there. As unchanged: `sqrt` united into a union that has both `PURE PROC (REAL) REAL` and `PROC (REAL) REAL`, which contains the `PROC` constituent; `sqrt` where a union with the `PURE PROC` constituent alone is required, rejected as a routine text there is; `sqrt` as the operand of an operator with a `PROC (REAL) REAL` operand; and a balanced operand with a `PURE PROC` alternative and `sqrt`, for an operator declared with a `PROC (REAL) REAL` operand and with a `PURE PROC (REAL) REAL` operand, which identifies the first as before, and for an operator declared with the `PURE PROC` operand alone, where `sqrt` is qualified.

The tests for the positions that qualify (§6.2, §6.3, §2.13.4.1) shall include: `sqrt` and a routine text, each rowed to a row of a `PURE PROC` mode, which are accepted and yield a row of one routine whose call yields what a call of the unit yields, and an unqualified routine value there, rejected with `E-MODE-3`; a balanced operand with a `PURE PROC` alternative and a routine text whose body does not satisfy the contract of §6.2, for an operator declared with a `PROC` operand and with a `PURE PROC` operand, in one range and in two, which identifies the first and accepts the text; the same operand for an operator declared with the `PURE PROC` operand alone, where the text is qualified and its body is rejected; a formula with two such operands for which operators are declared that need no operand, one operand and both operands qualified, in one range and in several, which identifies one that needs the fewest; and two operators of which one needs the first operand qualified and the other the second, in one range and in two, each formula rejected with `E-MODE-5`, beside the same formula with a cast of one operand, and with an operand that is a `PURE PROC` value as it stands, which are accepted.

The tests for the clauses of the extension (§1.6, §5.8) shall include: `DPAR BEGIN u1, u2 END`, with the yield of `DPAR (u1, u2)`, and `DPAR BEGIN u1 END`, rejected as `DPAR (u1)` is; after `ASYNC`, a closed clause in both styles, a conditional, a case and a conformity clause in both styles, a row display, a structure display, a vacuum, a `DPAR` clause and a `DPAR FOR` clause, each with the outcome of the same clause enclosed in a closed clause; a conditional clause after `ASYNC` whose enquiry applies a variable that is assigned to before the future is awaited, without effect on the outcome, and one whose enquiry fails, where the failure is the outcome of the future and no failure of the creating task; and as rejected, a loop clause and a parallel clause after `ASYNC`, and a collateral clause where the mode of the future’s value is neither a row nor a structure mode.

The suite shall contain positive and negative tests for each of the following extension rules:

- firm balanced operands with a locally strong relaxing alternative;
- rejection when no alternative supplies a firm determining yield;
- direct qualified operands without firm relaxing;
- direct uniting versus relaxing followed by uniting;
- reference-distinguished monadic and dyadic signatures;
- relevant outer-scope overloads, imports, aliases and flexible row modes;
- captured values used through slices, selections and balanced clauses;
- explicit private copies passed to reference parameters;
- ready and unready closure captures;
- self-recursive and permitted mutually recursive groups;
- rejection of cross-declaration and cross-module unresolved dependencies;
- forward future dependencies through pure procedures and pure operations;
- unchanged scope validity before and after future completion;
- unchanged scope and captured values after relaxing.

#### 10.3.1 Diagnostic codes

Every static check of this specification that rejects a construct carries a normative diagnostic code (see Reading conventions). Each code has a positive and a negative test. The codes, the sections that define them, and their meaning:

| Code | Defined in | Meaning |
|---|---|---|
| `E-SYN-53` | §1.7 | a reserved extension word declared as a mode indication, an operator or a priority in an extended-profile unit |
| `E-SYN-54` | §4.10 | a label definition or a completer directly in the prelude or the postlude of a module |
| `E-SYN-55` | §2.13.1 | bounds or `FLEX` in a declarer that `FUT` makes formal |
| `E-MODE-1` | §2.13.2 | `FUT M` with `M` not shareable |
| `E-MODE-2` | §2.13.2 | ill-formed recursive mode through `FUT` or `PURE PROC` |
| `E-MODE-3` | §2.13.4, §2.13.9, §6.3 | an unqualified routine value where a `PURE PROC` value is required; nothing coerces into `PURE PROC`. The identifier of an eligible standard routine that is qualified by its position (§6.3) is no such value; where a condition of §6.3 fails, the code applies to it as to any other |
| `E-MODE-4` | §2.13.7 | transput of a value whose mode contains `FUT` or `PURE PROC` |
| `E-MODE-5` | §2.13.4.1 | unresolved extension-induced coercion ambiguity; the case known is a formula for which one operator needs the first operand qualified by its position and another the second |
| `E-CAP-1` | §5.3.4 | free identifier of unqualified routine or format mode in a deterministic body |
| `E-CAP-2` | §5.3.2, §5.3.4 | free identifier of mode `REF M` with `M` not shareable, or `SNAPSHOT` of such a name |
| `E-CAP-3` | §5.3.4 | jump to a label declared outside the body |
| `E-CAP-4` | §5.3.4 | operator identified to an operation that is neither `PURE OP` nor in the deterministic primitive set |
| `E-CAP-5` | §5.3.2a, §5.3.4 | task capture depends on a binding not proven ready |
| `E-EFF-1` | §5.3.4 | assignation, identity relation, or name-yielding use of a captured identifier |
| `E-EFF-2` | §5.3.4 | call of a transput routine, or use of a `FILE`, `CHANNEL` or `FORMAT` value |
| `E-EFF-3` | §5.3.4 | `UP`, `DOWN`, `LEVEL`, or any `SEMA`-valued expression |
| `E-EFF-4` | §5.3.4 | call of a routine value whose mode is not `PURE PROC` |
| `E-EFF-5` | §5.3.4, §5.8 | `PAR` clause inside a deterministic body, or as the clause after `ASYNC` |
| `E-EFF-6` | §5.3.4 | body result mode not shareable |
| `E-EFF-7` | §5.3.4, §5.5 | `DPAR`, `DPAR FOR` or `ASYNC` in a position that is not strong, or in a void position |
| `E-EFF-8` | §2.13.2, §5.3.4 | `FUT VOID` |
| `E-PURE-1` | §6.2.1 | free identifier of mode `REF …` applied in a pure routine text, including under `SNAPSHOT` |
| `E-PURE-2` | §6.2.2 | pure closure has an external value dependency not proven ready |
| `E-PURE-3` | §6.2.3 | invalid recursive closure-group dependency |
| `E-PURE-4` | §2.13.5.1 | prohibited reference-distinguished operator family |

`E-LEX-1` named a check of §1.7 that Amendment 6 withdrew, because its case does not exist (Appendix A, A-56). The code is retired: no check carries it, it has no tests, and it shall not be given another meaning.

`E-PURE-4` needs no tests: no program is known that reaches it, because the rules applied before it, the Report’s rules of independence and identification, leave it nothing to reject. The rule that names the code stands, and the code shall not be given another meaning. Amendment 8 said the same of `E-MODE-5`. A program reaches that code: a formula for which one operator needs the first operand qualified by its position and another the second (§2.13.4.1). `E-MODE-5` therefore has its positive and its negative test, as every other code has (§10.3).

### 10.4 Parallel test classification

|Category|Content|Required check|
|-|-|-|
|1|uniquely determined Report behavior (DRF, or synchronisation-determined)|identical outcome across all scheduler configurations|
|2|Report-permitted alternatives (racy on inseparable or stowed locations)|outcome ∈ SC-IA outcome set (§4.4.3)|
|3|deterministic extension behavior|identical result or equivalent failure outcome|
|4|Report-undefined or progress-dependent (§0.7, §4.1, L4); transput event not mended, or a format that begins again with nothing changed (§3.8); a program that waits while a durable callback exists (§4.3); a yield that depends on how §9.1 takes an integral operand at a size where widening is not total|documented policy applied|
|5|implementation resource-limit behavior|controlled diagnostic|
|6|executions under relaxed memory mode (§4.4.5)|not Report-compatible; documented guarantees only|

### 10.5 Scheduler testing

Reproducible controls (worker count, seed, forced suspension at synchronization points and cancellation points); one-worker execution; oversubscription; randomized stealing; nested tasks; repeated future forcing; long-suspended tasks; cancellation under §5.11.2 with every ordering of child completion.

### 10.6 Memory tests

Closures retaining environments; names into rows and structures; flexible-row updates during concurrent reads; GC during task suspension; queued, abandoned and cancelled futures; stack switching; native roots; failure cleanup; the litmus suite of §4.4.6 and its extensions on every supported target.

### 10.7 Differential validation

Reference versus optimized; AOT versus JIT; single- versus multiple-worker; optimization disabled versus enabled. For nondeterministic Report programs, comparison uses the permitted outcome set, not byte-for-byte equality of a sampled run.

### 10.8 Transformation validation

Parallelization, speculation, copy-on-write, scope-check elimination and atomic-access elision (§4.4.4 escape analysis) each have dedicated regression tests. A transformation is not enabled merely because general examples continue to pass.

### 10.9 Floating-point determinism tests

Bitwise comparison of deterministic-extension results across all configurations of §10.7, including SIMD and scalar paths, for arithmetic, elementary functions, conversions, and library reductions over randomly generated and adversarial inputs. For the operators of §9.1 the inputs include, at each size, integral operands that are not values of the real mode of that size and, where widening is not total, integral operands beyond `L max real`.

---

## 11. Implementation sequence

### 11.1 Milestone A — semantic baseline

Pinned baseline manifest with selected alternatives, undefined-situation policies and inseparability width; parser and iterated identification; modes and coercions including hips; values, names, rows, transient names, closures; scope analysis with dynamic checks and necessary-environ scopes; executable reference semantics including an SC-IA interleaving scheduler; IR sharing classification.

### 11.2 Milestone B — complete Report execution

Complete Standard Environment; formats and transput; parallel clauses and semaphores; termination of siblings and the deadlock policy; program structure (§4.9); comprehensive conformance tests; the litmus suite. A controlled logical-task scheduler suffices.

### 11.3 Milestone C — production runtime and native execution

Typed IR and verified lowering; native code generation honouring §4.4.4; precise GC with complete roots; concurrent scheduler with cancellation points; AOT/reference differential testing.

### 11.4 Milestone D — deterministic extensions

Qualified modes in the mode system (§2.13); shareability, capture and effect checking with the diagnostic codes; `PURE PROC` and `PURE OP`; `SNAPSHOT`; `DPAR` and `DPAR FOR`; `FUT`, `ASYNC`, `AWAIT`; failure outcomes, selection and cancellation; floating-point policy conformance; purity classification of the Standard Environment; first extension libraries.

### 11.5 Milestone E — optimization and interactive execution

Justified automatic parallelization; atomic-access elision by escape analysis; row-operation chunking and SIMD under §5.12.3; closure and allocation optimization; JIT/REPL; performance diagnostics. Optimization follows semantic validation and never defines semantics retroactively.

---

## Appendix A — Catalogue of removed and corrected constructs

This catalogue is normative in one respect: nothing listed here may be reintroduced without a new entry in Appendix B first. Each release appends its own entries.

|Id|Removed in|Construct or claim|Why it was wrong|Replacement|
|-|-|-|-|-|
|A-01|1.1 (wording 1.2)|a “hipping” coercion|hips are syntactic strong-position constructs in the RR (§2.5); hipping existed in the 1968 Report and was removed by the Revision—it was not a Release 1.0 invention, but reintroducing it was|§2.5|
|A-02|1.1|reversed context hierarchy; “strong = no coercions”|contradicts RR 6.1|§2.6|
|A-03|1.1|greedy first-applicable coercion algorithm|incomplete|§2.7|
|A-04|1.1|bounds as static type parameters; bounds-unification|bounds are runtime properties|§2.2|
|A-05|1.1|equal-mode→row / unequal-mode→structure display rule|displays are contextual|§2.8|
|A-06|1.1|`REF T` → `HEAP T` coercion; `HEAP` as mode constructor|no such mode|§2.5|
|A-07|1.1 (wording 1.2)|“a variable is not an identity declaration”|RR 4.4 defines it as one; what matters is name identity|§2.4|
|A-08|1.1|heap allocation grants scope|allocation ≠ scope|§2.11|
|A-09|1.1|static-only scope checking rejecting legal programs|violates Report fidelity|§2.10|
|A-10|1.1|formats as strings of literal directives|loses executable semantics|§3.7|
|A-11|1.1|`#` as end-of-line comment|breaks paired Report comments|§1.1|
|A-12|1.1|channel mutex described as deterministic ordering|mutual exclusion only|§3.8|
|A-13|1.1|implicit transactional rollback; replay of transput|cannot undo observable effects|§4.7|
|A-14|1.1|STM `atomic` as rollback bypass|unspecified interaction with everything|Appendix B|
|A-15|1.1|implicit awaiting coercion|changes operator identification|§2.13.4, §5.9|
|A-16|1.1|purity inferred from absence of stores; purity ⇒ totality|unsound|§6.2, §6.4|
|A-17|1.1|stack-allocated objects invisible to GC|unsound|§8.4|
|A-18|1.1|W-grammar engine as complete oracle; recursive prediction as syntax error|unvalidated|§1.5|
|A-19|1.1|replacing `PAR` with new constructs|`PAR` is Report language|§1.2, §4.2|
|A-20|1.1|“every cycle through `REF` or `PROC`” well-formedness|not RR 7.4|§2.3|
|A-21|1.1|generic elementwise lifting as a Report facility|not in the Report|§3.5, §9.4|
|A-22|1.1|byte-for-byte equality of one sampled run as conformance for nondeterministic programs|tests the schedule, not the language|§10.7|
|A-23|1.2|`seq (u1; …; un)`|identical to the Report closed clause|none|
|A-24|1.2|semicolon separator in `dpar`|semicolon means “go on” to every ALGOL 68 reader; collateral separator is the comma|§1.6, §5.5|
|A-25|1.2|lowercase extension words `dpar`, `async`, …|bold words are stropped like Report bold words|§1.6|
|A-26|1.2|“flexibility checking” as a dynamic operation|flexibility is static; transient names were omitted|§2.2|
|A-27|1.2|join-all failure handling with no cancellation|forgoes the main benefit of isolation; a diverging later sibling blocked a fixed outcome|§5.11.2|
|A-28|1.2|unspecified memory model and inseparability granularity|§0.4 fidelity was unverifiable|§4.4|
|A-29|1.2|prohibition of implicit snapshots with no explicit alternative|made plain-variable inputs unusable|§5.3, `SNAPSHOT`|
|A-30|1.2|void `dpar`; `FUT VOID`|purposeless under isolation|`E-EFF-7`, `E-EFF-8`|
|A-31|1.2|shareability “established by analysis”|undecidable as stated; it is a property of modes|§5.2|
|A-32|1.2|“purity excludes mutable reads” without qualification|argument-reachable reads and writes are harmless and necessary|§6.2|
|A-33|1.2|silence on RR 10.1/10.4/10.5 program structure and on modules|“complete Report” claim was unverifiable|§4.9, §4.10|
|A-34|1.2|“chunk size is not a semantic parameter”|false for floating-point reductions|§3.6, §5.12.3|
|A-35|1.2|`PURE PROC` ⇄ `PROC` conversion left undefined|ALGOL 68 has no subtyping; a decision was unavoidable|§2.13.4 relaxing, strong only|
|A-36|1.2|collateral default order unspecified|§0.5(3) unenforceable|§0.4 selected alternatives, §4.1|
|A-37|1.2|`dpar (u)` with one unit; `dpar` in non-strong positions|contradicts display rules|§1.6, §5.5|

| Id | Removed in | Construct or claim | Replacement |
|---|---|---|---|
| A-38 | 1.3 | “strong-only” interpreted as requiring every enclosing construct to be strong | local-position rule, §2.6 |
| A-39 | 1.3 | resolving a balanced non-strong clause by checking all alternatives strongly against an operator’s desired mode | Report balancing derivations, §2.7 |
| A-40 | 1.3 | unspecified choice between direct union injection and relaxing followed by injection | §2.13.4 preference rule |
| A-41 | 1.3 | capture permitted to hide a prohibited reference-only overload family | §2.13.5.1 |
| A-42 | 1.3 | eligibility described as exclusively mode-based | mode, binding-readiness and group checks, §5.0 |
| A-43 | 1.3 | shareable mode treated as proof of initialized immutable closure capture | frozen-environment rules, §6.2 |
| A-44 | 1.3 | future acyclicity justified only by directly visible future creation order | transitive dependency invariant, §5.9 |
| A-45 | 1.3 | future scope derived from the oldest or currently retained environment | fixed scope obligations, §2.13.8 |
| A-46 | 1.3.1 Amendment 1 | silence on which failure is the program failure when several constituents of a Report parallel clause fail, and on whether a failure or `deadlock` prevails | one failure, unspecified which, the others discarded; a failure excludes `deadlock`, §4.3 |
| A-47 | 1.3.1 Amendment 2 | silence on an event routine that returns `TRUE` without mending the condition, which left an implementation to repeat the call without end (RR 10.3.1.6.dd) or to give up after a number of calls of its own choosing | failure of class `event not mended` when the condition recurs with nothing changed; no retry limit; documented departure from the Report, §3.8 and §0.4 |
| A-48 | 1.3.1 Amendment 3 | silence on whether a durable callback, which foreign code may call at any moment, is an external event that can unblock a task; a program that waits to be called back could be failed with `deadlock` | a source of external events from its creation to its release: no `deadlock` while one exists, the condition assessed again from the release of the last; §4.3 and Companion F §4.4 |
| A-49 | 1.3.1 Amendment 3 | silence on a jump or a failure that would leave a callback while the foreign code that called it has not returned, which left an implementation to abandon foreign code in the middle of a call | held until the foreign call returns; the callbacks of that call yield a pending value meanwhile; of several outcomes for one return the first, the others discarded; §4.3, §8.8 and Companion F §5.6 |
| A-50 | 1.3.1 Amendment 3 | Companion F §4.5 (Draft 1): a callback from a thread the runtime does not know “attached” to a fresh logical task, which left open on which thread it is elaborated | elaborated as a logical task of its own on the runtime’s threads while the foreign thread waits; PA/68 code never runs on such a thread; §8.1 and Companion F §4.5; attaching is deferred, Appendix B |
| A-51 | 1.3.1 Amendment 3 | Companion F §6 and `E-FFI-8` (Draft 1): every runtime intrinsic closed to programs, although Companion F §4.4 tells programs to use `callback` and `release callback` | those two may be declared by a program, once for each routine mode, and are checked where they are declared; every other intrinsic stays closed; Companion F §6 and §10 |
| A-52 | 1.3.1 Amendment 4 | silence on a label definition or a completer directly in the prelude or the postlude of a module, which left an implementation to accept a label that a published routine or the postlude could jump to after the prelude has been completed | rejected with `E-SYN-54`; enclosed clauses and routine texts inside a module keep the Report’s rules; jumps that leave a module are not affected; §4.10 |
| A-53 | 1.3.1 Amendment 4 | silence on the kind of the declarer that follows `FUT` and of the declarers of `PURE PROC` (§1.6 said only `FUT mode`), which left an implementation to require bounds after `FUT` in an actual declarer, or to admit `FLEX` there and so to hold `FUT STRING` and `FUT [] CHAR` for different modes | formal declarers in every context, as those of `PROC` are: no bounds, no `FLEX`, a mode indication deflexed, nothing elaborated; `E-SYN-55` after `FUT`; §2.13.1 |
| A-54 | 1.3.1 Amendment 5 | silence on the operators that widen an integral operand (RR 10.2.3.3.o, 10.2.3.5.a to d, 10.2.3.7.p, r, u, w, 10.2.3.11.n, o) at a size whose integers mostly have no real of that size close to them, which RR 2.1.3.1.e assumes away; the Report’s definitions there make a comparison with most integers a real overflow, fail sums whose result is a value of the format, and hold one real equal to every integer that rounds to it | where widening is not total the integral operand is taken at its exact value: the arithmetic rounded once (selected alternative), the comparisons exact and no real overflow (documented departure, §0.4); the widening coercion, the casts and `I` unchanged; §9.1 |
| A-55 | 1.3.1 Amendment 5 | silence on the precision with which a widened integral operand enters an operation, which left an implementation that computes a shorter real format in a longer one to take the integer exactly where the Report’s definition has a yield for every operand, so that a formula and the same formula with the operand widened by a cast differed | where widening is total the Report’s definitions as written: the integer is rounded to the real mode of its size first, and more precision is excess intermediate precision; §9.1 and §5.12.3(3) |
| A-56 | 1.3.1 Amendment 6 | §1.7: an import diagnosed with `E-LEX-1`, and renaming required of the module facility, for an extended-profile unit that imports a Report-profile unit exporting an indication spelled like a reserved extension word; with it §0.3, which let separately compiled units declare their profile and so allowed for a module of the Report profile. There is none: a profile is selected for a program (decision D88; manifest, section 5) and a module is read as extended-profile text by every compilation that accesses it, so the rule had no case, its code could be neither issued nor tested as §10.3.1 requires, and the requirement bound the module facility to a mechanism without a use | a profile is that of the particular program alone, and a module is extended-profile text in every compilation, where a declaration of such a word is `E-SYN-53`; no rule for the import and no renaming required by this document; `E-LEX-1` retired and not given another meaning; §0.3, §1.7, §4.10, §6.3, §10.3, §10.3.1 |
| A-57 | 1.3.1 Amendment 6 | §3.8 (Amendment 2): an event held not mended when the condition recurs and what the test depends on is as it was, the book, the position, the logical end and the bounds. A routine that had changed something else of the file failed at the first test, one that gives the file another event routine among them, although the Report calls an event routine again, “not necessarily the same one”, and of a file that has changed nobody can say that the repetition would never end | the state of the file compared: the book with its logical end and bounds, the position, what has been written, the event routines, the terminator and the conversion key, the moods, the format and the place reached in it; settings compared by what they are, reading no change; a routine that changes the file at every call and never mends is called without end, as in the Report; the departure of §0.4 narrower; §3.8, §0.4, §10.3 |
| A-58 | 1.3.1 Amendment 7 | §3.8 (Amendments 2 and 6): silence on a format that begins again after `FALSE` and comes to its end once more for the same value; the Report calls the routine at every end | failure of class `event not mended` at the second end where the state of the file is unchanged; a further documented departure (§0.4); a jump out of an event routine named as outside the rule for every event; §3.8, §0.4, §0.7, §8.8, §10.3, §10.4 |
| A-59 | 1.3.1 Amendment 8 | §6.2, §6.3: qualification held to be a property of routine texts alone, so that an eligible routine of the Standard Environment, which a pure routine text may call, could be handed where a `PURE PROC` is required only in a wrapper written for it, as in `map (xs, (REAL x) REAL: sqrt (x))`; `sqrt` itself was `E-MODE-3` there | the identifier of such a routine is qualified by its position where a routine text in its place would be, the mode required has the parameter and result modes of the routine itself, and no derivation exists without the qualification; no coercion, and the routine keeps its Report mode in every other position, which declaring the routines `PURE PROC` would not allow, since an operator with a `PROC` operand would cease to take them; §6.3, §2.13.4, §2.13.4.1, §2.13.9, §5.3.1, §5.12.1, §6.2, §9.3, §10.3, §10.3.1 |
| A-60 | 1.3.1 Amendment 8 | §4.3: a failure in a constituent terminates its siblings as a jump does, a sibling inside a foreign call at the call’s return, which may never come | the failure and a jump to `stop` do not wait for such a call; §4.3, §8.9 |
| A-61 | 1.3.1 Amendment 8 | §10.3.1: a positive and a negative test required of every code, also of `E-MODE-5` and `E-PURE-4`, which no program is known to reach | the two need no tests; their rules and meanings stand; §10.3.1 |
| A-62 | 1.3.1 Amendment 8 | §3.8 (Amendment 6): “the moods of the file” listed as a part of the state that is compared, against the paragraph after the list, by which an event routine that has only turned the reading or the writing mood has changed nothing where the Report’s routine sets that mood again | the item is struck: no mood is a part of the state, and an event routine that has only turned a mood of the file has changed nothing; A-57 is to be read without the moods; §3.8, §10.3 |
| A-63 | 1.3.1 Amendment 9 | §1.6, §5.3, §5.8: a closed clause alone after `ASYNC`, so that a choice clause or a display needed brackets of its own around it, as in `ASYNC (IF c THEN a ELSE b FI)`, and a text that wrote `ASYNC IF c THEN a ELSE b FI` was one that the syntax did not produce | any enclosed clause, strong in the mode of the future’s value and in either style: a closed, a conditional, a case or a conformity clause, a display, a `DPAR` or `DPAR FOR` clause; the whole clause is the deterministic body, its enquiry clause included, and is elaborated in the task; a loop clause and a parallel clause are void and stay rejected, with no check added; no program that was accepted changes its meaning; §1.6, §5.3, §5.3.4, §5.8, §10.3, §10.3.1 |
| A-64 | 1.3.1 Amendment 9 | §1.6: `DPAR` shown with round brackets alone, which left open whether `DPAR BEGIN u1, u2 END` is a `DPAR` clause, as `PAR BEGIN u1, u2 END` is a parallel clause of the Report | the brackets of `DPAR` are a pack of the Report, in the brief style or in the bold one (RR 1.3.3.d, 3.1.1.B); the brackets after `PURE PROC` are a brief pack, as after `PROC` (RR 4.6.1.p); §1.6, §10.3 |
| A-65 | 1.3.1 Amendment 9 | §6.2, §6.3 (Amendment 8): silence on a unit that is rowed to a row of a `PURE PROC` mode; its position could be read as one of the row mode, which qualifies nothing, so that `[] PURE PROC (REAL) REAL fs = sqrt` was `E-MODE-3` on one reading and a row of one qualified routine on the other | what is rowed is a strong coercee (RR 6.6.1.a) and stands in a strong position of the mode of the elements: a routine text there is a pure routine text, and the identifier of an eligible standard routine is qualified; an unqualified routine value there is `E-MODE-3`; uniting, whose coercee is meek, qualifies nothing as before; §6.2, §6.3, §2.13.4, §10.3 |
| A-66 | 1.3.1 Amendment 9 | §2.13.4.1, §6.2 (Amendment 8): the condition that nothing else fits given for the identifier of a standard routine alone, so that a routine text as an alternative of a balanced operand had two derivations, one as an unqualified text beside an alternative that relaxes and one qualified by its position, and nothing chose between them | one rule for both kinds of unit: a derivation that qualifies a unit by its position is admitted only where none exists in which the unit is taken as it stands; an operator that fits with every operand as it stands is identified, in whatever range it is declared, and a text that is not qualified is not held to the contract; determined before the preference for derivations without relaxing; §2.13.4.1, §2.13.4, §6.2, §6.3, §10.3 |
| A-67 | 1.3.1 Amendment 9 | §2.13.4.1 (Amendment 8): silence on a formula both of whose operands are balanced clauses with a unit that a position may qualify, where one operator needs the first operand qualified and another the second; and §10.3.1 (A-61), which required no tests of `E-MODE-5` because no program was known to reach it | the operator that needs the fewest operands qualified: none, then one, then both; where one needs the first and another the second, neither is admitted, in whatever ranges they are declared, and the formula is `E-MODE-5`; a cast of an operand says which is meant; the code has its positive and its negative test again, `E-PURE-4` needs none as before, and A-61 is to be read without `E-MODE-5`; §2.13.4.1, §10.3, §10.3.1 |


## Appendix B — Deferred research

Not part of this release; each proposal shall specify its interaction with scope, identity, transput, failures, synchronization, termination and the memory model before becoming normative:

* deterministic parallel mutation through verified disjoint ownership (would permit effectful void `DPAR`);
* multi-dimensional `DPAR FOR` comprehensions and `WHILE`-bounded comprehensions;
* user-defined associative reductions with a verifiable associativity contract;
* a cancellation API for futures; structured, catchable failure values;
* implicit snapshot capture of free names in pure routine texts; the present release permits frozen capture of already-ascribed shareable values only;
* multiple user tasks and a non-empty system task list;
* transactional shared-memory extensions; irrevocable phases; commit-ordered buffered output; compositional atomic transactions;
* implicit future coercions;
* a formal relaxed memory model for §4.4.5 with litmus-based conformance;
* automatic effect inference across foreign interfaces;
* a validated executable implementation of the Report’s complete two-level grammar.
* recursive pure closure groups spanning separate declarations, unlike defining lists, or separately compiled units.
* attaching a thread of foreign code to the runtime for the duration of a callback, for C libraries bound to the thread they call from (Companion F §4.5).

---

## Appendix C — Editorial changes in Release 1.3.1

Release 1.3.1 changes no requirement. The following editorial defects of Release 1.3 were corrected:

* Header and status: release number 1.3.1, status line stating the editorial-only supersession.
* §2.13.4: the editing instruction left in the text (“Retain the existing coercion table, but replace the relaxing rule and add the following paragraphs.”) was removed; the coercion table, the paragraph on strong-only relaxing and the “Relaxing” bullet list are kept together as the normative text. The two versions agree: the table fixes the position of the relaxing step among the coercions, the bullets fix its local-strong-position nature and what relaxing does not change.
* §2.13.4: the unnumbered level-3 heading “Preference over derivations involving relaxing” became §2.13.4.1 at the level below §2.13.4; §2.13.5.1 is at the level below §2.13.5. Surplus blank lines before §2.13.5 removed.
* §5.2: the change note (“This replaces the overly broad sentence …”) was removed and the replacement it announced was applied: the sentence declaring any mode containing `REF` non-shareable now excludes `REF` occurring only in the parameter and result signatures of a `PURE PROC` constituent, as the shareable-leaf rule of the same section requires. The block-quoted rules of that section are ordinary normative paragraphs now.
* §5.3.4: the fragment row for `E-CAP-5` reads “capture of a binding whose readiness cannot be established (§5.3.2a)”; the cross-reference to `E-PURE-4` became its own row, restating the application-site check that §2.13.5.1 already imposes on deterministic bodies.
* §7.3: the last sentence was made grammatical without changing its content (explicit representation of frozen capture slots, closure-group construction and freezing, and fixed future scope obligations suffices for IR verification).
* §4.7 and Appendix B: references to “Release 1.2” as the current release now read “this specification” and “this release”.
* §10.3: the change-log blocks “New diagnostics” and “Required tests” became normative content: the test list is part of §10.3, and §10.3.1 consolidates every diagnostic code of the specification with its defining section and meaning. The meanings of `E-MODE-5`, `E-CAP-5`, `E-PURE-2`, `E-PURE-3` and `E-PURE-4` are those of the former table; the others are taken from their defining sections.
* Markdown escaping artifacts (`\[`, `\*`, `\---`, `\_`, `\.` in numbered headings) removed throughout; `*` in code remains the multiplication symbol.
* No disagreement between duplicated passages was found that required flagging.

---

**Foundation principle:** PA/68 shall first preserve ALGOL 68’s meaning, then exploit its permitted concurrency. Additional determinism shall be obtained through explicit, enforceable, mode-based contracts—not inferred from unspecified order, not promised by a rollback mechanism that cannot undo observable effects, and never assumed where it cannot be proven.

---

### References

* Revised Report on the Algorithmic Language ALGOL 68, ALGOL Bulletin Supplement 47 edition (errata to end of 1978): [https://softwarepreservation.computerhistory.org/ALGOL/report/Algol68_revised_report-AB.pdf](https://softwarepreservation.computerhistory.org/ALGOL/report/Algol68_revised_report-AB.pdf)
* Same edition, index and chapter files: [http://archive.computerhistory.org/resources/text/algol/algol_bulletin/AS47/INDEX.HTM](http://archive.computerhistory.org/resources/text/algol/algol_bulletin/AS47/INDEX.HTM)
* Computer History Museum ALGOL collection: [https://softwarepreservation.computerhistory.org/ALGOL/](https://softwarepreservation.computerhistory.org/ALGOL/)
* Hibbard, *A Sublanguage of ALGOL 68* (ALGOL 68S), for the static-only profile precedent: [https://archive.computerhistory.org/resources/text/algol/ACM_Algol_bulletin/1064075/frontmatter.pdf](https://archive.computerhistory.org/resources/text/algol/ACM_Algol_bulletin/1064075/frontmatter.pdf)
* Lindsey and Boom, *A Modules and Separate Compilation Facility for ALGOL 68*, ALGOL Bulletin 43 (1978), for the form of a module’s prelude and postlude (§4.10): [https://jemarch.net/algol-bulletin-43.pdf](https://jemarch.net/algol-bulletin-43.pdf)
* GNU Algol 68 manual, *Writing modules*, for the same form as the stage-0 compiler implements it: [https://gcc.gnu.org/onlinedocs/ga68/Writing-modules.html](https://gcc.gnu.org/onlinedocs/ga68/Writing-modules.html)
* IEEE Std 754-2019, *IEEE Standard for Floating-Point Arithmetic*, clauses 5.1 and 5.4, for an operation as its exact result rounded once to the format of its destination, whatever the formats of its operands (§9.1): [https://doi.org/10.1109/IEEESTD.2019.8766229](https://doi.org/10.1109/IEEESTD.2019.8766229)

