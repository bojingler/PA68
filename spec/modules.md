# Separate Compilation and Modules — Parallel ALGOL-68 (“PA/68”)

## Companion document M, Draft 3 (2026-11-14)

**Status:** Draft of the module facility referred to by Foundation §4.10. Normative once adopted; implementation-facility material, not Report language. Draft 2 replaces Draft 1 (2026-11-04) by the owner's decision of 2026-11-13: the facility is the one of Lindsey and Boom, and this document says where PA/68 adds to it and where its extensions need a regime of their own. Section 11 lists those places; section 10 says what the implementation does not do yet. Draft 3 (2026-11-14) takes two further decisions of the owner into Draft 2: a program may specify that `stop` revokes (§3.4 (8)), and holes for ALGOL 68 text with their egg packets are not provided (§6.4).

### Reading conventions

* “Foundation §n” refers to the Foundation Specification, Release 1.3.1. “RR” refers to the Revised Report in the edition pinned by Foundation §0.2.
* “LB” refers to C. H. Lindsey and H. J. Boom, *A Modules and Separate Compilation Facility for ALGOL 68*, ALGOL Bulletin 43 (AB43.3.2), p. 19 to 53. Its formal definition is written as sections of the Report: “LB 3.6.2.a” is rule a of its section 3.6.2; “LB p. n” is a page of the Bulletin.
* Code uses UPPER stropping. Grammar is schematic in the style of Foundation §1.6; LB's two-level grammar is the definition.
* A paragraph marked **Extension** is PA/68's own and not part of LB. A paragraph marked **PA/68** is a rule that the extensions of the Foundation need and on which LB, knowing the Report's language only, is silent.
* `E-MOD-n` are normative diagnostic codes; wording is not normative.

---

## 1. Purpose and position

### 1.1 Purpose

The Report names independent compilation as a design aim (RR 0.1.4.3) but defines no module facility. PA/68 provides one so that the compiler, the runtime and user libraries can be written as separately compiled units with checked interfaces. The facility is an **implementation facility outside the Report** (Foundation §4.10). It is available in both profiles.

### 1.2 The proposal followed

The facility is the one LB defines, which the IFIP Working Group 2.1 subcommittee on ALGOL 68 support released so that implementers "use the formulation here given, so as to avoid proliferation of dialects" (LB p. 19). Sections 2 to 4 and 6.3 restate it; where they differ from LB without a mark of section 11, LB holds and this document has an error. What LB leaves to the implementation (the notation of interfaces, how a module that is not declared is found, the commands of a compilation system; LB p. 27, 41, 51) is defined in sections 5 and 6.

### 1.3 Compatibility obligation

1. A complete Report-profile program text compiled with the module facility disabled has exactly its Report meaning. The facility reserves no bold word in that mode.
2. With the facility enabled, the bold words of LB 9.4.1.d are symbols in every unit: `MODULE`, `ACCESS`, `DEF`, `FED`, `PUB`, `POSTLUDE` and `NEST`. LB's eighth word, `EGG`, is no symbol here and stays an indication like any other (§6.4). Enabling the facility is an explicit compilation option recorded in artifacts (Foundation §0.3); a program that uses one of these words as an indication is then rejected with `E-MOD-1`, never reinterpreted. Nothing here changes the meaning of a program that compiles in both modes.
3. The bootstrap compiler is compiled by GNU Algol 68, which implements a part of LB; section 9 names the part the bootstrap sources keep to (decision D9).

### 1.4 Terms

The terms are LB's. **Module** — a module text together with the environ necessary for it (a scene; LB 4.9.2.a). **Module indication** — the bold word a module declaration ascribes a module to. **Revelation** — `ACCESS` followed by module calls. **Controlled clause** — the enclosed clause of an access clause (LB p. 20). **Module call** — an applied module indication in a revelation, with or without `PUB`. **Invoke**, **revoke** — to elaborate the prelude of a module for an access clause, and its postlude afterwards (§3.4). **Publicize** — to mark a declaration of a prelude with `PUB`, so that an accessor sees what it declares. **Indicator** — an identifier, a mode indication, an operator or a module indication (RR 4.8.1.A as LB extends it). **Packet** — the unit of separate compilation (LB 10.6): a **particular program** or a **prelude packet** (a module declaration); LB's stuffing packets and definition module packets are not provided (§6.4). **User-prelude** — the part of the user task, between the particular prelude and the particular program, that holds the module declarations of the prelude packets (LB 10.1.1.f). **Program** — a collection of compatible packets with exactly one particular program (§6.3). **Library** — a collection of prelude packets. **Interface** — what compiling a module yields for the compilation of its accessors (§5).

---

## 2. Syntax

```text
module-declaration  ::= MODULE module-definition { "," module-definition }   -- a declaration: LB 4.9.1.a, 4.1.1.A
module-definition   ::= module-indication "=" module-text                    -- LB 4.9.1.b
module-text         ::= [ revelation ] DEF module-series FED                 -- LB 4.9.1.c
module-series       ::= module-prelude [ POSTLUDE postlude ]                 -- LB 4.9.1.d
module-prelude      ::= prelude-item { ";" prelude-item }                    -- LB 4.9.1.e
prelude-item        ::= unit | declaration                                   -- the unit strong and void
postlude            ::= unit { ";" unit }                                    -- strong and void; LB 4.9.1.f
declaration         ::= [ PUB ] common-declaration { "," [ PUB ] common-declaration }
                                                                             -- PUB only in a module prelude; LB 4.1.1.e
revelation          ::= ACCESS module-call { "," module-call }               -- LB 3.6.1.b, c
module-call         ::= [ PUB ] module-indication [ "[" import-list "]" ]    -- PUB only in the revelation of a module text; LB 3.6.1.d
access-clause       ::= revelation enclosed-clause                           -- an enclosed clause: LB 3.6.1.a, 1.2.2.A
import-list         ::= indicator { "," indicator }                          -- Extension: §4.3
module-indication   ::= bold-TAG
packet              ::= { pragmat } ( particular-program | prelude-packet )         -- no stuffing or definition module packets: §6.4
prelude-packet      ::= module-declaration                                   -- LB 10.6.1.d
```

* A module declaration is a declaration like any other: it may stand in any range, also in a module prelude, where it may be publicized (LB p. 20, 23).
* `PUB` stands before one common declaration (RR 4.1.1.a: a mode, priority, identity, variable, operation or module declaration with its joined definitions) and publicizes all that one declares. In `PUB INT a = 1, INT b = 2` there are two declarations and `b` is not publicized; in `PUB INT a = 1, b = 2` there is one.
* A module prelude may end with a declaration (LB 4.9.1.e). It has no labels and no completers of its own, and neither has a postlude: the syntax does not produce them, and Foundation §4.10 refuses them (`E-SYN-54`). A clause or a routine text in either keeps the Report's labels and completers (§3.2).
* An access clause is an enclosed clause (LB 1.2.2.A): it stands wherever one may, as a primary, in a cast, as the enclosed clause of another access clause (`ACCESS A ACCESS B (…)`), and as the particular program, whose labels, if any, stand before it (LB p. 33).
* A module indication is a bold word (RR 9.4.2.1). In one reach it is not independent of a mode indication or an operator of the same bold word (RR 7.1.1, which LB extends by no rule for module indications and applies to them in 10.6.1.e; LB p. 27): `MODE JSON = …` beside `MODULE JSON = …` is an error, as two modes `JSON` are.
* **Extension.** The language indications of formal holes (companion document F) are contextual bold words: such a word is recognised only in its position, where no indication can occur, and remains an ordinary indication elsewhere.
* Formal holes of other languages (`NEST C "symbol"`; LB 5.6) are specified in companion document F; LB's holes for ALGOL 68 text are not provided (§6.4).

---

## 3. Modules

### 3.1 Module declarations

The elaboration of a module declaration ascribes to each of its module indications the module composed of the module text and the environ necessary for it. Nothing of the text is elaborated (LB 4.9.2.b, c). A module may apply what the ranges around its declaration declare.

```algol68
MODULE LOGGER =
DEF INT fd = 2;
    PUB STRING originator;
    PUB PROC log = (STRING msg) VOID: write stderr ((originator /= "" | originator + ": " | "") + msg + REPR 10);
    log ("beginning of log")
POSTLUDE
    log ("end of log")
FED
```

### 3.2 The prelude

The prelude is a sequence of declarations and of units in a strong void position, elaborated in order when the module is invoked (LB 4.9.2.d).

* A declaration prefixed by `PUB` is **publicized**: the identifiers, mode indications, operators, priorities and module indications it declares are visible where the module is accessed. The others are visible in the module text only. Publicizing an identifier publicizes the name or value ascribed to it, with its mode. There are no secret modes: a publicized mode is its structure (RR 7.3; LB p. 22).
* An access clause may occur in a prelude as a unit; the declarations inside its enclosed clause belong to that clause and cannot be publicized (`E-MOD-7`).
* A unit of a prelude may be a jump. A jump out of the invocation leaves it without its postlude (§3.4 (6)).
* **A jump into a prelude that is done (X138, X184).** A prelude defines no label of its own (Foundation §4.10), but a clause of it may, and an event routine set there (D74) or a format a file keeps (D76) can come back to such a label when the prelude has been elaborated or was cut: that jump is `F-scope` at the jump, on every engine. A routine over a clause of the prelude that has ended (normally, by a jump, or by the failure that cut the prelude) is `F-scope` where the file calls it, before its jump (X237, D74): the clause's environ has ended, as a block's does.
* A jump in a clause of the prelude passes over declarations of that clause only (RR 5.4.4.2), which nothing outside the clause applies (D80 holds there as in any clause): no jump passes over what the prelude itself declares, since the prelude defines no label (Foundation §4.10; X202 gave such a jump a meaning until D123).
* **PA/68.** A prelude may contain `PAR` clauses and create futures. A publicized routine value that is a `PURE PROC` or `PURE OP` has a frozen environment (Foundation §6.2.2); its captured values are the prelude's values at the moment of its creation. A publicized variable is a potentially shared location under Foundation §4.4.4 as a variable of the same range would be.

### 3.3 The postlude

The postlude is a sequence of units in a strong void position, separated by go-on symbols: no declarations (`E-MOD-6`), and no labels and no completers of its own (LB 4.9.1.f; Foundation §4.10, `E-SYN-54`). It may apply every indicator of the prelude, publicized or not, and may contain access clauses.

### 3.4 Invocation and revocation

These are LB 3.6.2 and 4.9.2 in prose.

1. An access clause *N* is elaborated in an environ *E* as follows. While the revelation of *N* has a **first uninvoked module** *M* (2): *M* is **invoked**: its prelude is elaborated in a new environ established around the environ necessary for *M*, in which the indicators publicized by the modules of *M*'s own revelation are visible; then *N* is elaborated further with *M* invoked; when that has yielded, *M* is **revoked**: its postlude, if any, is elaborated in the environ of that invocation. When the revelation has no uninvoked module, the enclosed clause of *N* is elaborated in an environ in which the indicators the revelation reveals are declared, and its yield is the yield of *N* (LB 3.6.2.a). So the modules invoked for *N* are revoked in the inverse order of their invocation, when the enclosed clause has yielded, each time *N* is elaborated.
2. The first uninvoked module of a revelation is the module of its textually first module call that is not invoked in the nest of *N*, unless the text of that module has a revelation with a first uninvoked module of its own, which then is the one (LB 3.6.2.b). A module's own accessed modules are therefore invoked before it, in textual order.
3. Whether a module is invoked in a nest is a property of the text: a module is invoked in the nest of everything inside an access clause that invokes it, and inside its own module text (a module text that accesses its own module finds it invoked; LB 3.6.2.c). The choice of what an access clause invokes is therefore made at compile time (LB p. 34).
4. Every invocation has storage of its own. Access clauses neither of which contains the other invoke a module separately, one after the other or, in the constituents of a parallel clause, side by side; a module is shared by everything inside the access clause or module text that has invoked it. One access clause around the particular program gives its modules the life of the program.
5. The environs of the invocations made for *N* are newer in scope than *E* and older than every environ of the enclosed clause. The yield of *N* shall not be newer in scope than *E* (LB 3.6.2.a): a name of a variable that a module declares, or a routine that needs an invocation, cannot be yielded out of the access clause that made the invocation. A violation is `F-scope`, reported at compile time where it is seen there.
6. A jump out of an access clause, to a label of an enclosing range or to `stop`, leaves the invocations made for it without elaborating their postludes, as a jump leaves any range (LB p. 50). `stop` may be applied in a module (LB 10.6.1.d; the routines and the postlude of LB's own example of a stack end the program so, p. 21).
7. **PA/68.** A program failure (Foundation §8.8) elaborates no postlude: the runtime terminates all tasks, completes pending standard output and ends the program. A failure inside a postlude is a program failure. A task that is cancelled (Foundation §8.1) while it elaborates an access clause leaves it as a jump does.
8. **Extension: an end that revokes.** LB's `stop` ends the program as (6) says: no postlude is elaborated. PA/68 offers the other end beside it, in two forms, and neither changes what `stop` means in a program that does not ask for it.
   1. *The label `fin`.* The standard environment has, beside `stop`, the label `fin`. A jump to `fin` revokes, innermost first, every module that the jumping task has invoked and not yet revoked (their postludes are elaborated by that task, each in the environ of its invocation), and then is a jump to `stop`. A jump to `fin` while a postlude is being elaborated for it continues with the next module. `fin` is declared in the standard environment as `stop` is, so a declaration of the program hides it.
   2. *`stop` specified to revoke.* A particular program whose packet holds the pragmat `PR stop: revoke PR` specifies that `stop` itself revokes: in that program every jump to `stop`, in the particular program and in the modules invoked for it, is a jump to `fin`. The specification is the particular program's and holds for the whole user task; in a prelude packet the pragmat is `E-MOD-13`, since a module cannot decide how the programs that access it end (a module that needs its revocation at an end it makes itself jumps to `fin`).
9. **PA/68: what a module may say of the program around it** (X210, D117). The stacks are the one other thing: `PR main stack SIZE PR` and `PR task stack SIZE PR` in a packet say what its code needs at least, and every unit may say so, the particular program as much as a module given, found or compiled apart. A need composes where a policy does not: each stack is the largest any unit asks for, whatever the order of the units and whichever are compiled apart, and the program that asks for less than a module is told (`W-stack`). A packet compiled apart carries its need in its interface (§5.2).

### 3.5 Modules accessing modules

A module text may begin with a revelation: `MODULE A = ACCESS B, C DEF … FED`. What `B` and `C` publicize is visible in `A`'s prelude and postlude, and not where `A` is accessed, unless the module call has `PUB`: `ACCESS PUB B` makes `A` reveal what `B` reveals, and the invocation of `B` it shares (LB 4.9.1.c and the remark on p. 31).

A declaration that reaches one revelation by two ways is one declaration and no conflict: with `B = ACCESS PUB A DEF … FED` and `C = ACCESS PUB A DEF … FED`, `ACCESS B, C (…)` sees what `A` publicizes once (LB 3.6.1.e, p. 33), and `A` is invoked once for it (§3.4 (2)).

LB leaves a module that accesses itself through others without a meaning (the search for the first uninvoked module does not end). Here it is an error at compile time: a cycle among module texts' revelations is `E-MOD-8`. An access clause *inside* the text of the module it names is no cycle (§3.4 (3)).

---

## 4. Access clauses

### 4.1 Form and value

`ACCESS A, B enclosed-clause` is an enclosed clause. It invokes what §3.4 says and makes the indicators that the modules of its revelation reveal visible in its enclosed clause, which is any enclosed clause of the profile: closed, collateral, parallel, conditional, case, conformity, loop, access, and those of the extended profile. The access clause yields the value of its enclosed clause; the strength and required mode of its position are passed to that clause (LB 3.6.1.a). `PUB` has no place in the revelation of an access clause (`E-MOD-7`).

### 4.2 Identification

What one revelation reveals forms **one range** around the enclosed clause. The declarations revealed shall be independent as RR 7.1.1 has it for the declarations of one range (LB 3.6.1.f): two modules of one revelation publicizing the same identifier, the same bold word as a mode indication, an operator or a module indication, firmly related operators of one symbol, or two priorities of one operator, are `E-MOD-3`. The same declaration revealed twice is no conflict (§3.5). Nested access clauses are nested ranges and follow the Report's identification: an inner declaration hides an outer one.

An applied indicator may identify a declaration through one or more module calls (LB 7.2.2.b). Operator identification, coercion and balancing inside the enclosed clause are the Report's. A publicized priority declaration applies there as if declared in the range.

### 4.3 Selective import

**Extension.** LB's accessor sees all that a module reveals. `ACCESS A [ x, y, OPNAME, MODENAME ]` makes only the listed indicators of `A` visible. The list shall name indicators that `A` reveals (`E-MOD-4`). Priorities of listed operators come with them. A selective import changes nothing in invocation (§3.4): the whole module is invoked. In the revelation of a module text, `ACCESS PUB B [ … ]` reveals the listed indicators only.

A bracketed list after the module indication cannot be confused with an enclosed clause: `ACCESS A (…)` is a closed clause, and `ACCESS A [ … ]` cannot be a slice because a module indication is no value.

An import has no renaming: an indicator is visible under the spelling its module publicizes. No collision with a reserved word of the extensions asks for one (Foundation §1.7), and two modules that publicize one indicator are accessed by nested access clauses, where the inner one hides the outer one (§4.2). There is no §4.4; the sections behind it keep their numbers.

### 4.5 Profiles

**PA/68.** A profile is selected for a program and is the profile of its particular program alone; a module is extended-profile text in every compilation that reads it (Foundation §0.3), and its interface records that. Access by the profile of the accessor:

| Accessor | Rule |
|---|---|
| extended-profile text (a program of that profile, a module) | ordinary |
| a program of the Report profile | permitted only with a selective import list that names no indicator whose mode contains `PURE PROC` or `FUT` and no `PURE OP`; otherwise `E-MOD-5` |

The last rule keeps every qualified mode out of Report-profile text, where the profile's coercion and identification rules know nothing about them.

---

## 5. Interfaces

### 5.1 Role

Compiling a prelude packet yields, besides its object code, an **interface** of each module it declares: everything another compilation needs to check and use the module without its source (LB 10.7.2). LB leaves the notation to the implementation; this section defines PA/68's. Interfaces are the contract between separately compiled units; the Foundation's static checks (§2, §5, §6) are performed against them exactly as against declarations in the same packet.

### 5.2 Content

An interface carries, in a canonical and deterministic text form (`.pa68i`) that is also embedded in the object file in a section named `.pa68_exports`:

| Entry | Content |
|---|---|
| header | facility version, baseline manifest version (Foundation §0.2), profile of the unit, compilation options that affect meaning (Foundation §7.5) |
| modes | the mode graph of every publicized mode indication and of every publicized identifier and operator, hash-consed, with `PURE PROC` and `FUT` as constructor tags (Foundation §2.13.1); equivalence across units is structural (RR 7.3), never by spelling |
| identifiers | spelling, mode, whether a name (variable) or a value |
| operators | symbol, operand modes, result mode, priority for dyadic operators |
| mode indications | spelling and the mode graph node |
| modules | the module indications the module publicizes, with their interfaces |
| contracts | for every pure routine value and operation the interface describes, and for every value that holds or yields one: `verified` (the module's source was checked against Foundation §6.2 and §6.3 by the compiler, and so was everything the routine applies: no foreign function can be the value or be applied by it, but for what an accessor hands over as a value), `verified-over-trusted` (its own text was checked, and something it applies, directly or through others, is trusted), or `trusted` (taken at the word of a declaration: a hole marked `PURE` of companion document F, a second name of one, a value made with one, what a variable or another name holds, what a routine yields out of a name, or out of a routine, that is handed to it). A hole marked `PURE` counts so in whatever unit it stands, a unit given for a part of the standard environment included. What has no entry has the contract `none`: a pure routine value that an accessor obtains through such a declaration (a routine that assigns one to a name it is given) is `trusted` there. An entry may say less than holds, never more |
| readiness | the statement that every publicized binding is ready when the invocation's prelude has been elaborated, and for every publicized `PURE PROC`/`PURE OP` value that it is fully frozen (Foundation §6.2.2); a module cannot publicize an incomplete recursive closure group |
| revelation | the interface entries of modules accessed with `PUB`, attributed to their origin, and the modules the module invokes (what LB calls its access algorithms) |
| requirements | the modules accessed, with their interface digests; foreign libraries required (companion document F); the stacks its code needs, a line `stack main=KIB task=KIB` of the packet's own stack pragmats (X210), which the program's compilation takes as one more requirement |
| digest | a hash of the above (LB's unique code, 10.7.2); accessors record it, so a stale object is detected at link time (`E-MOD-9`) |

### 5.3 Trust

**PA/68.** A `trusted pure` contract is a programmer assertion that the compiler cannot verify. The compiler accepts it for eligibility decisions (Foundation §5.12, §6.3) and records in every artifact that the program depends on trusted contracts: an interface by the entries of §5.2, which go on through the modules that access it, an object and a program by the names of the foreign functions taken for pure. A `verified pure` contract is established by the compiler of the module. An accessor shall treat the two differently only in reporting; neither waives initialisation or scope requirements (Foundation §6.3).

An attempt to use a routine recorded `none` in a position requiring `PURE PROC` is a mode error (`E-MODE-3`), not a trust error. A mismatch between the trust status recorded in an interface and the status the accessor's options allow (for example an option forbidding trusted contracts in a build) is `E-MOD-10`.

### 5.4 Imposed interfaces

An interface of an earlier compilation may be **imposed** on the compilation of a module: the compiler then yields that interface again, so that the module's accessors need no recompilation, and fails if the module no longer fits it (LB p. 27, 41).

---

## 6. Locating modules and composing programs

### 6.1 Base names

LB leaves to the compilation system how a module that no packet at hand declares is found. The **base name** of a module is its indication with bold letters as lowercase letters and bold digits as digits (`GRAMPGRAMMAR` → `grampgrammar`). Interfaces are searched by base name in the search path, trying in order `base.pa68i`, `base.a`, `base.o`, `base.so` (archive, object and shared object files are searched for a `.pa68_exports` section).

### 6.2 Search path and module map

The search path is the current working directory, the directories given by `-I` and `-L` options in command-line order, and the installation's library directories. A **module map** (`--modules-map=basename=INDICATION[,INDICATION]…` or `--modules-map-file=file`) associates indications with another base name, so that one archive may provide several modules. When no interface is found: `E-MOD-2`.

### 6.3 Programs and libraries

The meaning of a collection of packets is that of the particular program in a user task whose user-prelude holds the module declarations of the prelude packets and nothing else (LB 10.6.2.a, 10.1.1.f): the modules of the packets are declared around the particular program and invoked by its access clauses. The packets of the standard environment are the standard prelude; no module call names them.

Exactly one packet of a program is a particular program (`E-MOD-11` otherwise). The module indications of a packet shall be absent from the nest they go into (LB 10.6.1.c to e): a module indication declared by two packets of a program, or found for a module call in two places of the search path that both declare it, is `E-MOD-12`. Packets are compiled separately to object files and combined by the system linker; the toolchain emits the module requirements as link inputs. All packets of a program shall be compiled against the same baseline manifest and compatible options (§5.2 header), checked at link time through the digests (`E-MOD-9`).

### 6.4 Holes and egg packets

**PA/68.** LB's holes for ALGOL 68 text are not provided (the owner's decision of 2026-11-14): there is no formal hole `NEST "a"` that a **stuffing packet** `EGG "a" = enclosed-clause` fills, and no **definition module packet** `EGG "a" = MODULE …` (LB 5.6, 10.6). A program is composed of prelude packets and one particular program (§6.3); what LB's top-down composition gives, a text compiled before the texts it leaves open, is not offered. `EGG` is therefore no symbol and may be declared as an indication; `NEST` is the symbol of the formal holes of other languages, which are companion document F's, and a hole without a language indication is a syntax error.

---

## 7. The Foundation's extensions

LB defines the facility for the Report's language. These are the rules the extensions of the Foundation need; they add to LB and take nothing of it back.

* **Deterministic bodies and pure routine texts (Foundation §5, §6).** An access clause inside a deterministic body or a pure routine text shall invoke nothing: every module of its revelation is invoked in its nest outside that body or text, else `E-EFF-9`. (Whether it is, is seen from the text: §3.4 (3).) What an invocation outside declares is for the body what a declaration of an enclosing range is: a publicized shareable value may be captured (C1), a publicized variable is captured by value (C2), a routine or operator comes under Foundation §5.3 and §6.2 as one of the program does.
* **The standard environment is no module (X136).** No access clause names `STANDARD` or `GA68` (`E-MOD-18`): what they declare is seen everywhere, and a module of the program's under such a name was taken for the standard environment without a word. `JIT`, the host of the interactive engine that the compiler's own sources access (the bootstrap compiler has a module of that name), may be named; such an access invokes nothing.
* **Bold words of different kinds hide each other (X136).** A mode indication, an operator or a priority declared in a range hides a module of the same bold word around that range (RR 7.1.1, 7.2.1: they are not independent; in one range they are `E-SYN-39`): an access clause in the range that names it is `E-MOD-19`. (X220c) So does one that a revelation reveals: what it reveals forms a range around its clause, its declarations apply there as if declared in that range (§4.2), and an access clause inside that names a module of that word around is `E-MOD-19`. A module declared in a range hides a mode of an outer range likewise.
* **What counts as a standard facility.** A module's declarations are no standard facilities: only the packets of the standard environment are exempt from the rules of Foundation §5.3 and §6.2, their facilities being bound statically (§5.12). These are the packets *given* to the compilation as the standard environment (`--standard`, or the installation's own; D79) that declare the modules `STANDARD`, `GA68` and `JIT`: a packet that declares one of them and is given otherwise is refused (`E-MOD-16`), and one given so that declares none of them (`E-MOD-17`); a file found for an access is never one of them (§10, "Locating modules").
* **Report parallelism (Foundation §4.4).** Access clauses in the constituents of a parallel clause invoke each for itself (§3.4 (4)); no invocation waits for another. A publicized variable of an invocation that several constituents are inside of is a shared location.
* **Futures (Foundation §2.13.8, §8).** A future created during an invocation has the scope the Foundation gives it; one that holds something of the invocation cannot leave the access clause (§3.4 (5)). A postlude may await futures and join parallel clauses it starts.
* **Failures and cancellation.** §3.4 (7).
* **Transput (Foundation §3.8).** Preludes and postludes may perform transput; the standard files are open during both.
* **Program structure (Foundation §4.9).** Module declarations stand in the user-prelude of the user task (§6.3); a module may not introduce a second user task or a system task.

---

## 8. Diagnostics

| Code | Meaning |
|---|---|
| `E-MOD-1` | a module facility word used as an indication while the facility is enabled |
| `E-MOD-2` | no interface (no source, §10) found for an accessed module |
| `E-MOD-3` | declarations revealed by one revelation that are not independent |
| `E-MOD-4` | selective import of an indicator the module does not reveal |
| `E-MOD-5` | profile mismatch: Report-profile unit accessing qualified publicized indicators |
| `E-MOD-6` | a declaration in a module postlude, units separated by commas in a prelude or a postlude (a label or a completer in either is `E-SYN-54`, Foundation §4.10) |
| `E-MOD-7` | `PUB` where nothing can be publicized: on a declaration outside a module prelude's own range, or in the revelation of an access clause |
| `E-MOD-8` | a cycle among the revelations of module texts |
| `E-MOD-9` | interface digest mismatch between compilation and link |
| `E-MOD-10` | trust status not permitted by the accessor's options |
| `E-MOD-11` | a program with no, or more than one, particular program |
| `E-MOD-12` | a module indication declared twice among the packets of a program, or twice in one range |
| `E-MOD-13` | the pragmat `PR stop: revoke PR` in a packet that is not the particular program (§3.4 (8)) |
| `E-MOD-14` | an access clause that invokes a module where the implementation cannot yet let it (§10); no rule of the facility |
| `E-MOD-15` | a module declaration where the implementation cannot yet take it (§10): declared in a range where no access clause invokes (a session, a module compiled for itself); no rule of the facility |
| `E-MOD-23` | units whose records disagree on the manifest version or the memory-model mode; `spec/observability.md` O-4.2 defines it |
| `E-LEX-1` | retired by Foundation Amendment 6 |
| `E-EFF-9` | an access clause that invokes a module inside a deterministic body or a pure routine text |
| `F-scope` | the yield of an access clause is newer in scope than the clause's environ (§3.4 (5)) |

---

## 9. Bootstrap subset

The stage-0 compiler is compiled by GNU Algol 68 (`doc/bootstrap.md`). The following part of this facility is what ga68 implements today and is therefore all that bootstrap sources use:

* `MODULE X = [ACCESS A, B] DEF … [POSTLUDE …] FED` as the whole of a source file, `PUB` on declarations, `ACCESS A, B` before an enclosed clause, `ACCESS PUB B` in a module's revelation; ga68 wants a prelude to end with a unit (write `SKIP` after a declaration-only prelude);
* the bootstrap sources access their modules in the revelation of each module text and around each particular program only, where the invocation of §3.4 and one elaboration per program are the same thing;
* ga68 reserves the module words whenever its `gnu68` dialect is selected (its default), which the bootstrap build uses; a module indication and a mode indication of the same bold word clash there as in §2;
* exports live in an object-file section named `.a68_exports`; an accessed module is found by its lowercase base name as `base.m68`, `base.so`, `base.a` or `base.o` in the current directory and the `-I`/`-L` directories, in that order; ga68 offers `-fmodules-map` and `-fmodules-map-file`;
* **not used** in bootstrap sources: module declarations inside a range, joined module definitions, `PUB MODULE`, access clauses that invoke inside a program, postludes, `fin` and the pragmat that makes `stop` revoke (GNU Algol 68 elaborates a module once, before the program), import lists, profiles, trust and readiness entries, `.pa68i` files and the digests of §5.2.

Bootstrap sources that need an indication from another module's interface mode (for example a `DIAGNOSTIC` from module `LEXER` used by module `NEUTRALIZE`'s interface) access that module explicitly: ga68 does not reveal the modes an interface mentions.

---

## 10. Implementation status (stage 1, 2026-11-16)

**Separate compilation, the first cut (M3, 0.3.0).** A prelude packet of one module is compiled for
linking (`pa68c --module`, `pa68nc -c`, `pa68cc -c`) into an object and an interface `base.pa68i` beside it: a header
(the format, the module, its key, the packet's file, the digest, the compiler, the engine and target, the standard
environment's fingerprint, the profile, the object, the interfaces it requires with their digests, how many values it has, the libraries it
links, what its object uses of the standard environment), the declarations packet (a module text of the declarations
other compilations need: the publicized ones and the private ones their carried texts apply, the texts of the
routines the optimiser may put in place or copy, of identities whose source is a denotation or an identifier, of
modes and priorities, and a hole `NEST PA68 "@pK ..."` for every other value, K its place in the object (the
definitions of values are counted in the order of the text, publicized or not, whatever commas join them; an accessor
counts them by the same rule and refuses an interface that has another number, `E-IR-100`), under the
declarer of its declaration (a declaration without a declarer under its source's mode: a routine text's for `PROC f = (INT
x) INT: ...` and for a procedure variable, the coercion pass's for a second name of a routine; X211); written where
the source has them, so that positions are the source's; comments are not carried, a Markdown document's fence lines
are, and such a packet is read as Markdown) and the packet's source.  The finder takes an interface `base.pa68i`
before a source `base.a68` or `base.a68.md` wherever on the search path each lies: the program's directory, which
comes before `-I`, may hold the sources and a directory given with `-I` their objects and interfaces.  An interface
that is older than its source is the build's affair, as an object is; one that does not fit what it requires is told
by the digests (`E-MOD-9`).  A compiled engine reads the declarations and links the object, the reference
interpreter and the sessions run the source it holds.  The digest covers what an accessor compiles and where it
stands: the header's facts, the packet's file as seen from the interface's directory, the declarations with the
blanks at the ends of their lines and the lines behind their last text left out.  So a change of the private part
that moves no carried text leaves it, and an accessor compiled before links with the new object; a change that moves
a carried text (a line inserted above it, a blank or a comment before one of its tokens on its line) changes it, and
the accessors are compiled again (`E-MOD-9` at the link): a failure inside a carried text that an accessor put in
place names the place the source has.  The abi is a hash of the interface's format, the compiler's version and the
runtime's header.  A routine or an operator whose text is not carried is a hole with the scope of its value
(`scope1`: it applies what the module's invocation declares, `scope0`: the primal scope, `scope2`: no newer than the
module's invocation, asked at run time: it applies what an accessed module declares, or is one of several values), and a module compiled
separately takes the age of the clause that invokes it as in the whole program (LB 3.6.2.c): what it hands on and a
variable older than the clause keeps is `F-scope` at the assignation.  A failure in a module's object names the
module's file as the program found it (the object takes its units' names from the program, `pa68n_KEY`).  A module
compiled separately has the static form only: an access clause that
would invoke it elsewhere than once in the particular program is `E-MOD-14`.  An interface that the compilation cannot
use is `E-MOD-20`, a declaration it cannot describe yet `E-MOD-21`, objects that do not belong together `E-MOD-9`
(at compile time from the requirements, at the link by the digest's symbol) and a missing object `E-MOD-2`.  The
standard environment stays in every program's compilation and object (D98).  The checks of a module compiled
separately are its compilation's (the command line's with its own pragmats applied), wherever its code runs (X222): the
interface says them (a header line `checks N`, covered by the digest), and an accessor takes them for every operation of
the module's text, in the module's object, in the runtime's helpers that code calls, in a routine of it the optimiser
puts in place, in a plain bound of a mode it declares, on every engine (the reference interpreter and the sessions run the
source under them); the pragmats of such a module's text are not the accessor's.  The contracts of §5.2 are header lines
`pure @pK MARK NAME`, K the place of the declaration, covered by the digest; the foreign functions an object takes for
pure are lines `pa68 trusts NAME` of its section `.pa68` (X248).  Not yet: the stack form across objects
(a module compiled separately and invoked in a routine), a module that a module compiled separately publicizes, the
library installed as objects, interfaces in the objects (`.pa68_exports`), archives and the module map, imposed
interfaces; the positions of a carried text read from the module's object (so that a change that moves
a carried text need not change the digest).

Stage 1 compiles **programs as wholes**: every accessed module is given to the compiler as a prelude packet or found by its name (below), in dependency order (the standard prelude first), lexed with one symbol table, skeletoned and parsed in parallel (`DPAR FOR`) and linked into one program before analysis, so that one analysis sees every declaration (`src/syntax/compilation.a68`).

**What Drafts 2 and 3 changed and the implementation has not yet followed** (work package M2):

* *Invocation (2026-11-14, 2026-11-16).* A module is invoked by the access clause that §3.4 names, in the order of §3.4 (2), and revoked when the enclosed clause of that access clause has yielded: its postlude is elaborated then, and not after a jump out of the clause, a jump to `stop` or a failure. A module that no access clause invokes is never elaborated (it is compiled all the same). `fin` and the pragmat `PR stop: revoke PR` are there (§3.4 (8)). An access clause invokes wherever it stands (§3.4 (4)): in a routine text at every call, in a loop at every turn, behind a label again after a jump, in the text of a module, and a module may be invoked by several access clauses of a program; every invocation has storage of its own, and recursion gives invocations inside one another. The implementation has two forms of a module and chooses one for each in a compilation: a module that is invoked once, by an access clause of the particular program that is elaborated once, has its storage laid out for the run and its routines are called directly; any other is elaborated by a routine at every invocation, and its accessors take what it declares from that invocation. The two forms differ in what a program can see in one thing, the scopes of the invocations of one clause (§11): laid out for the run they have one scope, on the stack each is newer than the one before. Otherwise only the cost shows, and an access clause around the program is the cheap one. **What is not implemented:** an access clause that invokes and stands in the text of a constituent of a parallel clause, also where a loop, a routine text or a label stands between, and one that stands directly in a format text or in a bound; each is `E-MOD-14`, which says where the clause stands, and the remedy is an access clause around that, or a routine that holds the clause: a routine with an access clause may be called in every constituent of a parallel clause (the constituents take turns, and what each invokes, revokes and leaves behind by a jump is kept apart), and in a format text or a bound a routine text, a loop or a label between is enough (since 2026-11-27: the clause is then elaborated in that routine, at every turn of that loop or behind that label, as any other). A mode of a module that is elaborated at every invocation, with a bound that is elaborated as a routine of its own (it declares, loops, generates locally, holds a routine text or applies its own mode again), is applied in that module's text and in the access clauses that invoke it, which the module hands the bound's routine (since 2026-11-27); in the text of another module that is elaborated at every invocation it is not at hand (`E-MOD-14`). Inside a deterministic body and a pure routine text the refusal is the facility's own (§7; `E-EFF-9`).
* *Scopes (2026-11-16, 2026-11-27).* The requirement of §3.4 (5) is checked for both forms of a module: what a module declares is of the environ of the invocation, a name or a routine of it that the access clause would yield is `F-scope`, and the compiler says so where it sees it (`W-scope`). Where the module's storage is laid out for the run this is the letter of LB only (the storage lives for the run, nothing dangles); until 2026-11-27 such a module kept the primal scope and `BEGIN REF INT r = ACCESS COUNTER (count); r := 5 END` ran. Between invocations: laid out for the run, the modules one access clause invokes, those its heads invoke included, have one scope (LB 3.6.2.c, p. 34), and a routine or a name of one may be kept by another; on the stack each is newer than those before it, and a module is newer than the modules it accesses, so a routine or a name of the newer one that is assigned to a variable of the older one is `F-scope` at the assignation (a deviation from LB, §11; the compiler does not tell the invocations of one clause apart and gives no warning there). A routine text in the enclosed clause of an access clause that applies, of what is newer than the clause, only what the clause's modules declare has the scope of the newest invocation among the modules whose declarations it applies (LB 3.6.2.a): it may be kept in a variable of that module and called by its postlude; where the module is elaborated at every invocation, the routine takes what it applies of the modules by value, as a frozen pure text does, so that it does not reach through the enclosed clause, which has ended when the postlude runs (since 2026-11-27; before, it had the scope of the place it stands in and was `F-scope` there). A routine text that cannot outlive the enclosed clause (only called where it is declared, handed to a routine that only calls it, kept by a variable of the enclosed clause that is only called, a text inside a deterministic body there) stays the routine over the frames around it. A mode whose bound is a plain unit is elaborated where the mode is applied, and a text that applies it takes along what the bound applies. **Stricter than §3.4 (5) in one case still:** such a routine text in the text of a module that is elaborated at every invocation, over what that module, or a module around it, takes from an accessed module that is elaborated at every invocation too, has the scope of the invocation of the innermost module in whose text it stands. **Not implemented for format texts:** a format text over what the modules of an access clause declare has the scope of the place it stands in (what is said above is for routine texts), so kept by a module that is elaborated at every invocation it is `F-scope`, where the static form runs it; LB gives a format text the scope of its necessary environ. A routine text or a format in a module's text over what another module of the static form declares, and nothing of its own module, has the scope of that other module; over what several others declare it has the scope of the newest of them. That holds for a text in a module that is elaborated at every invocation too, a module of a range included, over what modules of the static form declare.
* *`fin` in a deterministic body or a pure routine text* is `E-CAP-3`, as `stop` is there (since 2026-12-11, D114): both are labels of the standard environment, declared outside every body, and rule C4 of the Foundation (§5.3.1) refuses a jump to any label declared outside; the postludes pending are elaborated by a jump of the program's own flow only. (Until then such a jump ended the program as `stop` does.)
* *What has ended behind `fin` (2026-12-20, X242).* A jump to `fin`, or to `stop` where it revokes, terminates the
  elaboration of the whole particular program (`fin` is a label of the standard environment; RR 5.4.4.2), and the
  postludes pending are elaborated behind it. While they are, every environ of the particular program has ended but
  those of the modules not yet revoked and those the postludes make: a routine that a file calls over one fails with
  `F-scope` where it is called (D74, D76; a durable callback too), a jump to a label of one fails with `F-scope` at the
  jump (its clause is no longer being elaborated), and of the constituents of parallel clauses only the one that jumped
  and those made since run again. A plain call of a routine over such an environ, and the names of its storage, stay
  as they are: a module on the stack may need the program's frames around it, and nothing is given back. The normal
  end of the program and a `stop` that does not revoke elaborate no postlude through this path and are unchanged. A
  jump to `fin` inside a postlude terminates what it is in, the revocation too: it begins anew there, and what the
  revocation had made until then has ended with the rest.
* *`fin` in a constituent of a parallel clause* revokes what the other constituents have invoked and not yet revoked as well, the newest invocation first: the constituents of a parallel clause of the Report are of one task (§3.4 (8)).
* *Sessions and modules compiled for themselves.* The interactive engine elaborates every module when it first appears, before the input that brought it, and keeps it for the session; access clauses invoke nothing there and no postlude is elaborated. The same holds where the last packet given is itself a module (a module compiled for itself; the runtime core).
* *Module declarations in ranges (2026-11-16).* A module is declared in a packet of its own or in any range, with joined definitions (`MODULE A = DEF … FED, B = DEF … FED`): in the program, in a routine, in a loop, in the prelude of another module. The ranges are the Report's: one declared in the enquiry clause of a choice clause is seen in its parts, one declared in the WHILE part of a loop in the DO part, one declared in a prelude in the postlude (the head of a module text lies outside its prelude). Its indication is identified like any indicator: a module call names the module declared in the nearest range around it, else the module of a packet, so a module of a range hides a packet's module of the same indication; a declaration is seen in the whole of its range, so an access clause may stand before the declaration, and one module of a range may call another in its head; seen, not made: a module of a range is made where its definition is elaborated, and an access clause that invokes it before that fails (`F-undefined-value`, naming the module; the compiler warns where it sees it, `W-before`: D80 as the owner extended it, X153), also where the clause invokes it through the head of a module it invokes (LB 3.6.2.b applies the call in the head there: the failure is positioned at that call, since 2026-11-29), so the clause stands where it is elaborated behind the definition, in a routine called there for instance; a call of a module that the clause finds invoked in its nest applies nothing of the declaration (LB 3.6.2.d) and is not tested (until 2026-11-29 it was, where the clause invoked another module as well); each call is tested where LB 3.6.2.b takes its indication, in the search for the first uninvoked module: behind the invocations of the modules that search came to before it, before those that its own module's head invokes (since X220b; until then every call of a clause was tested before anything was invoked), so in `ACCESS A, B` with B not made yet the prelude of A runs before the failure, and a jump out of it leaves B untested; two of one indication in a range are `E-MOD-12`, and a call that no range around it and no packet answers is `E-MOD-2`. A module indication beside a mode indication or an operator of the same bold word in one range is `E-SYN-39` (§2). A cycle among the heads of the modules of ranges is `E-MOD-8` (§3.5); the head of a module declared inside a module's text may call that module, also with `PUB`, and a head may call its own module (§3.4 (3): there the module is invoked). The text of such a module is elaborated in the environ of its declaration, anew at every invocation (the second form above, always): it applies what the ranges around it declare (declared inside the text of a module: what that module declares, of the invocation it is elaborated in), a routine of it that applies nothing else has the scope of those ranges and may leave the access clause, and what it declares itself has the scope of the invocation. A routine text with an access clause of such a module needs the range that declares the module and cannot leave it (`F-scope`), and so for a module that the clause invokes through the head of a module it calls (LB 3.6.2.b): where the module whose text holds the routine text takes that module from whoever invokes it (a module revealed by the head of a module around), the routine text is of the invocation of the module whose text it is, as one that applies an identifier the module takes (2026-12-12; before, such a program was refused by the internal fault `E-IR-7`, or ran where the module around invoked the inner module itself); where that module is declared in a packet laid out for the run, nothing is handed on and the routine text keeps the scope it has without the clause. A module declared with `PUB` in the prelude of a module is publicized like any other indicator of that prelude (`PUB MODULE Counter = DEF … FED`): whoever accesses the outer module may access it, in the enclosed clause of an access clause and behind a head (with `ACCESS PUB` in a head the accessors of that module too). Every access clause of it invokes it anew, in the invocation of the outer module that the clause stands in; what it publicizes itself comes with an access of *it*, not of the outer module; a module that the accessor's own ranges declare hides it; two modules of one revelation that publicize one module indication, or one a module and the other a mode indication or an operator of one bold word, are `E-MOD-3`; in a chain of revelations (`ACCESS A ACCESS B (…)`) the later one is the inner range. `PUB` before the module of a packet publicizes nothing and is told (`E-MOD-7`). Its lifetimes are those of a module declared inside a module's text: what it declares is of its invocation, and a routine of it that applies only the outer module's declarations is of the outer invocation. **Not implemented:** a module declared in a range in a session of the interactive engine or in a module compiled for itself, where no access clause invokes (`E-MOD-15`). `PUB` before any other declaration that is not in a module prelude's own range is told too (`E-MOD-7`, since 2026-11-21): in the particular program, in a routine text, in a clause inside a prelude, in a postlude.
* *The Report profile (X155).* A program read with `--report` is read with the facility disabled (§1): its words are no reserved words there, and such a program accesses no module (`spec/manifest.md` section 5).
* Not implemented otherwise: selective import (§4.3), imposed interfaces (§5.4), the module map (§6.2), none of them in 1.0 (D131), and the diagnostics `E-MOD-4`, `E-MOD-5` and `E-MOD-10` (`E-MOD-6` and `E-MOD-11` are issued since X220a, the Foundation's `E-SYN-54` for a label or a completer in a prelude or a postlude since X220f). Separate compilation through `.pa68i` files is described below (“Separate compilation, the first cut”).

**Visibility (2026-11-13).** (X220e) A pragmat may stand before any symbol of an access clause, a module text or a priority declaration (RR 9.1.1.f) and changes nothing (RR 9.2): what the link reads of the tokens before the parse passes over it.  (X220c) What the parser reads before the identification (the operators a revelation brings, their priorities, its modes) follows the same ranges: what a revelation reveals lies around the range of its own clause, also where the clause is a parallel one (`PAR`, `DPAR`, `DPAR FOR`). A call that a bold word of another kind hides (§7, `E-MOD-19`) is refused by the identification; for the parser it names the module it would name if nothing hid it, so that the text is read as written and the refusal is the first thing told.  §3.2, §3.5 and §4.2 are implemented for every pass (`src/syntax/compilation.a68`, `src/sema/ident.a68`, `src/sema/modes.a68`): an accessor sees what a module publicizes and what the modules reveal that its revelation calls with `PUB`, in a range that the revelation opens around its controlled clause (around the prelude, for the revelation of a module text); a declaration revealed by two ways is one; two that are not independent are `E-MOD-3`; nested access clauses are nested ranges. One `PUB` marks one declaration with its joined definitions. `PUB` in the revelation of an access clause is `E-MOD-7`; a module indication declared by two packets is `E-MOD-12`; a prelude may end with a declaration. A module given with a program and named by no access clause is declared and not seen. Until this date the `DEF` range of every prelude enclosed all the units behind it, so a unit saw every declaration of every unit before it, publicized or not, accessed or not. The packets of the standard environment are still such ranges (the standard prelude lies around the program), and a unit outside the standard environment sees of them what is publicized (`tests/mod/visible.a68` and the refusals beside it).

**Sessions.** The inputs of the interactive engine are no packets: for the user they are one serial clause, an input seeing what the inputs before it declare. `pa68i` writes each input as a module of its own in a unit of its own, and such a unit keeps the old regime: its range stays open for the inputs behind it and for the program, with all it declares. A module that an input accesses is a module as everywhere: what it publicizes is seen in the access clause that names it, not in the inputs that follow (`tests/repl/modules.in`).

**Locating modules (2026-11-11).** Since programs are compiled as wholes, what §6 says of interfaces holds of sources for now: a module that a unit accesses and that no packet given declares is searched by its base name (§6.1) as `base.a68` or `base.a68.md`, and the file is taken when it declares the module (a file of that name which holds something else is passed over). The search path is that of §6.2 with two additions that a compilation from sources needs: the working directory, *the directory of the particular program*, the `-I` and `-L` directories in command-line order, *the directories of the environment variable `PA68_LIB`*, and the installation's library (the directory `lib` beside the directory of each prelude packet). A module found is PA/68 text; it is placed before the first packet that accesses it and after the modules it accesses itself. `E-MOD-2` reports a module for which no such file is found, with the directories searched; `E-MOD-8` an access that closes a cycle among the modules found (packets given by name keep their order and are not checked for cycles; an access inside the text of the module it names closes none, §3.5). No file is searched under the indications `STANDARD`, `GA68` and `JIT`: the packets of the standard environment are taken on trust (the rules of §7 do not hold for them, and only they have intrinsics), so they are the packets given to the tool, and a file that merely lies on the path is not one (`E-MOD-2`, saying so; until 2026-11-17 a file `jit.a68` on the path was taken, with every check off).

**Modules and the deterministic extensions (2026-11-11).** The second rule of §7 is implemented: inside a pure routine text or a deterministic body, a publicized variable, routine or operator of a module comes under the rules of the Foundation Specification §5.3 and §6.2 exactly as a declaration of the particular program does, and so does everything a module's own routine texts apply. Only the packets that define the standard environment (the modules `STANDARD`, `GA68` and `JIT`) are exempt. The implementation took every packet before the particular program for the standard environment until that date.

---

## 11. This document and Lindsey and Boom

| Place | Kind | What |
|---|---|---|
| §1.3 | PA/68 | the words of the facility are reserved only where the facility is enabled (the Foundation's obligation to the Report profile); LB adds them to the Report's symbols |
| §3.2, §7 | PA/68 | purity, shared locations, futures, deterministic bodies: rules for what LB's language does not have |
| §2, §3.2, §3.3 | PA/68 | a label or a completer directly in a prelude or a postlude, which LB's syntax does not produce, is refused with a code of the Foundation (§4.10, `E-SYN-54`); a clause or a routine text in either keeps the Report's |
| §3.4 (7) | PA/68 | failures and cancellation elaborate no postlude |
| §3.4 (8) | Extension | an end of the program that revokes: the label `fin`, and `stop` itself where the particular program specifies it with `PR stop: revoke PR` |
| §3.4 (5), §10 | PA/68 | where the modules are elaborated at every invocation, the modules one access clause invokes (those its heads invoke included) are not of one scope: each is newer than those before it, where LB 3.6.2.c gives the invocations of one clause one scope (p. 34). Each invocation lives in the frames of the continuation before it, and a routine or a name of a newer one kept by an older one would outlive its storage: memory safety needs the order. Laid out for the run, they have one scope as in LB. The form a module takes is decided by the whole program: one access clause elsewhere that invokes the module where it is not elaborated once (in a routine, say) puts it and the modules invoked with it on the stack, so a line elsewhere can make `F-scope` of a program that the static form runs |
| §3.5 | PA/68 | a cycle among revelations is an error at compile time; LB leaves it without a meaning |
| §4.3 | Extension | selective import |
| §4.5, §5.3 | PA/68 | profiles; contracts and trust in interfaces |
| §5, §6.1, §6.2 | implementation matter | the notation of interfaces and the finding of modules, which LB leaves to the compilation system |
| §6.3 | PA/68 | a module indication declared twice is an error with a code |
| §5.4 | LB, not implemented | imposed interfaces |
| §6.4, §1.3, §2 | PA/68, less than LB | holes for ALGOL 68 text, stuffing packets and definition module packets are not provided; `EGG` is no symbol |

Draft 1 differed from LB in more, without saying so: modules as packets only and one to a packet; a prelude ending with a unit; an access clause as a unit; one elaboration of a module per program with every postlude at the program's end, also after `stop`; module storage with the scope of the program; `PUB` for a whole declaration list and in every access list; a conflict where one declaration is revealed twice; a module and a mode of one bold word side by side; no access clause in a postlude. All of these are LB's now. Draft 1 had no holes for ALGOL 68 text either; Draft 2 took them from LB and Draft 3 leaves them out again, this time said (§6.4).
