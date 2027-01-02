# Separate Compilation and Modules — Parallel ALGOL-68 (“PA/68”)

## Companion document M, Draft 3

**Status:** Draft of the module facility referred to by Foundation §4.10. Normative once adopted;
implementation-facility material, not Report language.

The facility is the one of Lindsey and Boom. This document says where PA/68 adds to it and where its extensions need a
regime of their own.

Section 11 lists those places. Section 10 says what the implementation does not do.

### Reading conventions

- “Foundation §n” refers to the Foundation Specification, Release 1.3.1. “RR” refers to the Revised Report in the
  edition pinned by Foundation §0.2.
- “LB” refers to C. H. Lindsey and H. J. Boom, *A Modules and Separate Compilation Facility for ALGOL 68*, ALGOL
  Bulletin 43 (AB43.3.2), p. 19 to 53. “LB p. n” is a page of the Bulletin.
- LB's formal definition is written as sections of the Report: “LB 3.6.2.a” is rule a of its section 3.6.2.
- Code uses UPPER stropping. Grammar is schematic in the style of Foundation §1.6; LB's two-level grammar is the
  definition.
- `E-MOD-n` are normative diagnostic codes; wording is not normative.

### The two marks

A mark holds for all that stands under its heading, the headings below that one included.

| Text marked | is |
|---|---|
| **Extension** | PA/68's own, and not part of LB |
| **PA/68** | a rule that the extensions of the Foundation need, and on which LB, knowing the Report's language only, is silent |

### Contents

| Section | Subject | Parts |
|---|---|---|
| [1](#1-purpose-and-position) | why there is a facility, the proposal followed, the obligation to the Report, terms | [1.1](#11-purpose), [1.2](#12-the-proposal-followed), [1.3](#13-compatibility-obligation), [1.4](#14-terms) |
| [2](#2-syntax) | the grammar, and what it leaves to say | [2.1](#21-the-grammar), [2.2](#22-a-module-declaration-is-a-declaration), [2.3](#23-what-one-pub-marks), [2.4](#24-the-ends-and-the-labels-of-a-prelude), [2.5](#25-the-places-of-an-access-clause), [2.6](#26-one-bold-word-of-two-kinds), [2.7](#27-the-words-of-formal-holes), [2.8](#28-where-the-holes-are-specified) |
| [3](#3-modules) | declarations, preludes, postludes, invocation and revocation, modules accessing modules | [3.1](#31-module-declarations), [3.2](#32-the-prelude), [3.3](#33-the-postlude), [3.4](#34-invocation-and-revocation), [3.4 (1)](#34-1-the-elaboration-of-an-access-clause), [3.4 (2)](#34-2-the-first-uninvoked-module), [3.4 (3)](#34-3-what-is-invoked-in-a-nest), [3.4 (4)](#34-4-storage), [3.4 (5)](#34-5-scopes), [3.4 (6)](#34-6-jumps), [3.4 (7)](#34-7-failures-and-cancellation), [3.4 (8)](#34-8-an-end-that-revokes), [3.4 (9)](#34-9-what-a-module-may-say-of-the-program-around-it), [3.5](#35-modules-accessing-modules) |
| [4](#4-access-clauses) | access clauses: form, identification, selective import, profiles | [4.1](#41-form-and-value), [4.2](#42-identification), [4.3](#43-selective-import), [4.5](#45-profiles) |
| [5](#5-interfaces) | what an interface holds, trust, imposed interfaces | [5.1](#51-role), [5.2](#52-content), [5.3](#53-trust), [5.4](#54-imposed-interfaces) |
| [6](#6-locating-modules-and-composing-programs) | how a module is found, and what a program is made of | [6.1](#61-base-names), [6.2](#62-search-path-and-module-map), [6.3](#63-programs-and-libraries), [6.4](#64-holes-and-egg-packets) |
| [7](#7-the-foundations-extensions) | modules and the extensions of the Foundation | [7.1](#71-deterministic-bodies-and-pure-routine-texts), [7.2](#72-the-standard-environment-is-no-module), [7.3](#73-bold-words-of-different-kinds-hide-each-other), [7.4](#74-what-counts-as-a-standard-facility), [7.5](#75-report-parallelism), [7.6](#76-futures), [7.7](#77-failures-and-cancellation), [7.8](#78-transput), [7.9](#79-program-structure) |
| [8](#8-diagnostics) | the diagnostic codes | |
| [9](#9-bootstrap-subset) | the part of the facility that the bootstrap sources use | [9.1](#91-what-ga68-implements-of-it), [9.2](#92-what-ga68-does-otherwise), [9.3](#93-what-bootstrap-sources-do-not-use) |
| [10](#10-implementation-status) | what PA/68 provides, and what it does not | [10.1](#101-separate-compilation), [10.2](#102-programs-as-wholes), [10.3](#103-invocation), [10.4](#104-scopes), [10.5](#105-fin), [10.6](#106-sessions-and-modules-compiled-for-themselves), [10.7](#107-module-declarations-in-ranges), [10.8](#108-the-report-profile), [10.9](#109-not-implemented-otherwise), [10.10](#1010-visibility), [10.11](#1011-locating-modules), [10.12](#1012-modules-and-the-deterministic-extensions) |
| [11](#11-this-document-and-lindsey-and-boom) | every place where this document and LB differ | [11.1](#111-the-scopes-of-the-invocations-of-one-clause) |

---

## 1. Purpose and position

### 1.1 Purpose

The Report names independent compilation as a design aim (RR 0.1.4.3) but defines no module facility.

PA/68 provides one so that the compiler, the runtime and user libraries can be written as separately compiled units with
checked interfaces.

The facility is an **implementation facility outside the Report** (Foundation §4.10). It is available in both profiles.

### 1.2 The proposal followed

The facility is the one LB defines. The IFIP Working Group 2.1 subcommittee on ALGOL 68 support released it so that
implementers "use the formulation here given, so as to avoid proliferation of dialects" (LB p. 19).

Sections 2 to 4 and 6.3 restate it. Where they differ from LB without a mark of section 11, LB holds and this document
has an error.

LB leaves to the implementation the notation of interfaces, how a module that is not declared is found, and the commands
of a compilation system (LB p. 27, 41, 51). Sections 5 and 6 define them.

### 1.3 Compatibility obligation

#### 1.3 (1) With the facility disabled

A complete Report-profile program text compiled with the module facility disabled has exactly its Report meaning. The
facility reserves no bold word in that mode.

#### 1.3 (2) With the facility enabled

The bold words of LB 9.4.1.d are symbols in every unit: `MODULE`, `ACCESS`, `DEF`, `FED`, `PUB`, `POSTLUDE` and `NEST`.
LB's eighth word, `EGG`, is no symbol here and stays an indication like any other (§6.4).

Enabling the facility is an explicit compilation option recorded in artifacts (Foundation §0.3).

A program that uses one of these words as an indication is then rejected with `E-MOD-1`, never reinterpreted. Nothing
here changes the meaning of a program that compiles in both modes.

#### 1.3 (3) The bootstrap compiler

The bootstrap compiler is compiled by GNU Algol 68, which implements a part of LB. Section 9 names the part that the
bootstrap sources keep to.

### 1.4 Terms

The terms are LB's.

| Term | What it is |
|---|---|
| **module** | a module text together with the environ necessary for it (a scene; LB 4.9.2.a) |
| **module indication** | the bold word to which a module declaration ascribes a module |
| **revelation** | `ACCESS` followed by module calls |
| **module call** | an applied module indication in a revelation, with or without `PUB` |
| **controlled clause** | the enclosed clause of an access clause (LB p. 20) |
| **invoke**, **revoke** | to elaborate the prelude of a module for an access clause, and its postlude afterwards (§3.4) |
| **publicize** | to mark a declaration of a prelude with `PUB`, so that an accessor sees what it declares |
| **indicator** | an identifier, a mode indication, an operator or a module indication (RR 4.8.1.A as LB extends it) |

#### Terms of separate compilation

| Term | What it is |
|---|---|
| **packet** | the unit of separate compilation (LB 10.6): a **particular program** or a **prelude packet** (a module declaration). LB's stuffing packets and definition module packets are not provided (§6.4) |
| **user-prelude** | the part of the user task, between the particular prelude and the particular program, that holds the module declarations of the prelude packets (LB 10.1.1.f) |
| **program** | a collection of compatible packets with exactly one particular program (§6.3) |
| **library** | a collection of prelude packets |
| **interface** | what compiling a module yields for the compilation of its accessors (§5) |

---

## 2. Syntax

### 2.1 The grammar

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

### 2.2 A module declaration is a declaration

A module declaration is a declaration like any other: it may stand in any range, also in a module prelude, where it may
be publicized (LB p. 20, 23).

### 2.3 What one `PUB` marks

`PUB` stands before one common declaration and publicizes all that this one declares. A common declaration is a mode,
priority, identity, variable, operation or module declaration with its joined definitions (RR 4.1.1.a).

| Written | Declarations | Publicized |
|---|---|---|
| `PUB INT a = 1, INT b = 2` | two | `a`, and not `b` |
| `PUB INT a = 1, b = 2` | one | `a` and `b` |

### 2.4 The ends and the labels of a prelude

A module prelude may end with a declaration (LB 4.9.1.e).

It has no labels and no completers of its own, and neither has a postlude: the syntax does not produce them, and
Foundation §4.10 refuses them (`E-SYN-54`).

A clause or a routine text in either keeps the Report's labels and completers (§3.2).

### 2.5 The places of an access clause

An access clause is an enclosed clause (LB 1.2.2.A). So it stands wherever one may:

- as a primary;
- in a cast;
- as the clause after `ASYNC` (Foundation §5.8; §7.1);
- as the enclosed clause of another access clause (`ACCESS A ACCESS B (…)`);
- as the particular program, whose labels, if any, stand before it (LB p. 33).

### 2.6 One bold word of two kinds

A module indication is a bold word (RR 9.4.2.1). In one reach it is not independent of a mode indication or an operator
of the same bold word.

That is RR 7.1.1, which LB extends by no rule for module indications and applies to them in 10.6.1.e (LB p. 27).

So `MODE JSON = …` beside `MODULE JSON = …` is an error, as two modes `JSON` are.

### 2.7 The words of formal holes

**Extension.** The language indications of formal holes (companion document F) are contextual bold words. Such a word is
recognised only in its position, where no indication can occur, and remains an ordinary indication elsewhere.

### 2.8 Where the holes are specified

Formal holes of other languages (`NEST C "symbol"`; LB 5.6) are specified in companion document F. LB's holes for ALGOL
68 text are not provided (§6.4).

---

## 3. Modules

### 3.1 Module declarations

The elaboration of a module declaration ascribes to each of its module indications the module composed of the module
text and the environ necessary for it. Nothing of the text is elaborated (LB 4.9.2.b, c).

A module may apply what the ranges around its declaration declare.

```algol68 module logger.a68
MODULE LOGGER =
DEF STRING mark = ": ";
    PUB STRING originator;
    PUB PROC log = (STRING msg) VOID: print (((originator /= "" | originator + mark | "") + msg, newline));
    log ("beginning of log")
POSTLUDE
    log ("end of log")
FED
```

A program that accesses it:

```algol68 program
ACCESS LOGGER (originator := "reader"; log ("one line read"))
```
```output
beginning of log
reader: one line read
reader: end of log
```

### 3.2 The prelude

The prelude is a sequence of declarations and of units in a strong void position, elaborated in order when the module is
invoked (LB 4.9.2.d).

#### What is publicized

A declaration prefixed by `PUB` is **publicized**: the identifiers, mode indications, operators, priorities and module
indications it declares are visible where the module is accessed. The others are visible in the module text only.

Publicizing an identifier publicizes the name or value ascribed to it, with its mode.

There are no secret modes: a publicized mode is its structure (RR 7.3; LB p. 22).

#### An access clause in a prelude

An access clause may occur in a module prelude as a unit. The declarations inside its enclosed clause belong to that
clause and cannot be publicized (`E-MOD-7`).

#### Jumps out of a prelude, and back into one that is done

A unit of a prelude may be a jump. A jump out of the invocation leaves it without its postlude (§3.4 (6)).

A prelude defines no label of its own (Foundation §4.10), but a clause of it may.

An event routine set in such a clause, or a format that a file keeps, can come back to the label when the prelude has
been elaborated or was cut. That jump is `F-scope` at the jump, on every engine.

#### A routine over a clause that has ended

A routine over a clause of the prelude that has ended is `F-scope` where the file calls it, before its jump. The
clause's environ has ended, as a block's does.

It is so whether the clause has ended normally, by a jump, or by the failure that cut the prelude.

#### A jump over declarations

A jump in a clause of the prelude passes over declarations of that clause only (RR 5.4.4.2). Nothing outside the clause
applies them.

The rule for an application before its declaration (`W-before`, `F-undefined-value`) holds there as in any clause.

No jump passes over what the prelude itself declares, since the prelude defines no label (Foundation §4.10).

#### Parallelism and purity

**PA/68.** A prelude may contain `PAR` clauses and create futures.

A publicized routine value that is a `PURE PROC` or `PURE OP` has a frozen environment (Foundation §6.2.2). Its captured
values are the prelude's values at the moment of its creation.

A publicized variable is a potentially shared location under Foundation §4.4.4 as a variable of the same range would be.

### 3.3 The postlude

The postlude is a sequence of units in a strong void position, separated by go-on symbols. It has

- no declarations (`E-MOD-6`);
- no labels and no completers of its own (LB 4.9.1.f; Foundation §4.10, `E-SYN-54`).

It may apply every indicator of the prelude, publicized or not, and may contain access clauses.

### 3.4 Invocation and revocation

The items of this section are LB 3.6.2 and 4.9.2 in prose, but for those with a mark, (7) to (9).

### 3.4 (1) The elaboration of an access clause

An access clause *N* is elaborated in an environ *E* as follows (LB 3.6.2.a). While the revelation of *N* has a **first
uninvoked module** *M* (2):

1. *M* is **invoked**: its prelude is elaborated in a new environ established around the environ necessary for *M*. The
   indicators publicized by the modules of *M*'s own revelation are visible in it.
2. *N* is elaborated further with *M* invoked.
3. When that has yielded, *M* is **revoked**: its postlude, if any, is elaborated in the environ of that invocation.

#### When every module is invoked

When the revelation has no uninvoked module, the enclosed clause of *N* is elaborated in an environ in which the
indicators the revelation reveals are declared. Its yield is the yield of *N*.

So the modules invoked for *N* are revoked in the inverse order of their invocation, when the enclosed clause has
yielded, each time *N* is elaborated.

### 3.4 (2) The first uninvoked module

The first uninvoked module of a revelation is the module of its textually first module call that is not invoked in the
nest of *N*.

But if the text of that module has a revelation with a first uninvoked module of its own, then that one is it (LB
3.6.2.b).

A module's own accessed modules are therefore invoked before it, in textual order.

### 3.4 (3) What is invoked in a nest

Whether a module is invoked in a nest is a property of the text. It is invoked in the nest of everything inside

- an access clause that invokes it;
- its own module text behind the head, from `DEF` on (a module text that accesses its own module finds it invoked; LB
  3.6.2.c).

The choice of what an access clause invokes is therefore made at compile time (LB p. 34).

### 3.4 (4) Storage

Every invocation has storage of its own.

Access clauses neither of which contains the other invoke a module separately: one after the other or, in the
constituents of a parallel clause, side by side.

A module is shared by everything inside the access clause or module text that has invoked it. One access clause around
the particular program gives its modules the life of the program.

### 3.4 (5) Scopes

The environs of the invocations made for *N* are newer in scope than *E* and older than every environ of the enclosed
clause.

The yield of *N* shall not be newer in scope than *E* (LB 3.6.2.a). So these cannot be yielded out of the access clause
that made the invocation:

- a name of a variable that a module declares;
- a routine that needs an invocation.

A violation is `F-scope`, reported at compile time where it is seen there.

### 3.4 (6) Jumps

A jump out of an access clause, to a label of an enclosing range or to `stop`, leaves the invocations made for it
without elaborating their postludes, as a jump leaves any range (LB p. 50).

`stop` may be applied in a module (LB 10.6.1.d; the routines and the postlude of LB's own example of a stack end the
program so, p. 21).

### 3.4 (7) Failures and cancellation

**PA/68.** A program failure (Foundation §8.8) elaborates no postlude: the runtime terminates all tasks, completes
pending standard output and ends the program. A failure inside a postlude is a program failure.

A task that is cancelled (Foundation §8.1) while it elaborates an access clause leaves it as a jump does.

### 3.4 (8) An end that revokes

**Extension.** LB's `stop` ends the program as (6) says: no postlude is elaborated.

PA/68 offers the other end beside it, in two forms. Neither changes what `stop` means in a program that does not ask for
it.

#### 3.4 (8) 1: the label `fin`

The standard environment has, beside `stop`, the label `fin`. A jump to `fin`

1. revokes, innermost first, every module that the jumping task has invoked and not yet revoked: that task elaborates
   their postludes, each in the environ of its invocation;
2. then is a jump to `stop`.

A jump to `fin` while a postlude is being elaborated for it continues with the next module.

`fin` is declared in the standard environment as `stop` is, so a declaration of the program hides it.

#### 3.4 (8) 2: `stop` specified to revoke

A particular program whose packet holds the pragmat `PR stop: revoke PR` specifies that `stop` itself revokes. In that
program every jump to `stop`, in the particular program and in the modules invoked for it, is a jump to `fin`.

The specification is the particular program's and holds for the whole user task.

In a prelude packet the pragmat is `E-MOD-13`, since a module cannot decide how the programs that access it end. A
module that needs its revocation at an end it makes itself jumps to `fin`.

### 3.4 (9) What a module may say of the program around it

**PA/68.** Beside (8), the stacks are the one thing that a packet says of the program around it. `PR main stack SIZE PR`
and `PR task stack SIZE PR` in a packet say what its code needs at least.

Every unit may say so: the particular program as much as a module given, found or compiled apart. A packet compiled
apart carries its need in its interface (§5.2).

A need composes where a policy does not: each stack is the largest any unit asks for, whatever the order of the units
and whichever are compiled apart.

The program that asks for less than a module is told (`W-stack`).

### 3.5 Modules accessing modules

A module text may begin with a revelation: `MODULE A = ACCESS B, C DEF … FED`.

What `B` and `C` publicize is visible in `A`'s prelude and postlude, and not where `A` is accessed, unless the module
call has `PUB`.

`ACCESS PUB B` makes `A` reveal what `B` reveals, and the invocation of `B` it shares (LB 4.9.1.c and the remark on p.
31).

#### One declaration by two ways

A declaration that reaches one revelation by two ways is one declaration and no conflict (LB 3.6.1.e, p. 33).

With `B = ACCESS PUB A DEF … FED` and `C = ACCESS PUB A DEF … FED`, `ACCESS B, C (…)` sees what `A` publicizes once. `A`
is invoked once for it (§3.4 (2)).

#### Cycles

LB leaves a module that accesses itself through others without a meaning: the search for the first uninvoked module does
not end.

Here it is an error at compile time: a cycle among module texts' revelations is `E-MOD-8`.

A head that calls its own module is the smallest cycle. The module is invoked in the nest of its series, which begins
behind `DEF`, and its head stands before that (LB 4.9.1.c, 3.6.2.b, c; pp. 30, 33, 34).

An access clause *inside* the text of the module it names, behind `DEF`, is no cycle (§3.4 (3)).

---

## 4. Access clauses

### 4.1 Form and value

`ACCESS A, B enclosed-clause` is an enclosed clause. It invokes what §3.4 says, and makes the indicators that the
modules of its revelation reveal visible in its enclosed clause.

That clause is any enclosed clause of the profile: closed, collateral, parallel, conditional, case, conformity, loop,
access, and those of the extended profile.

The access clause yields the value of its enclosed clause. The strength and required mode of its position are passed to
that clause (LB 3.6.1.a).

`PUB` has no place in the revelation of an access clause (`E-MOD-7`).

### 4.2 Identification

What one revelation reveals forms **one range** around the enclosed clause. The declarations revealed shall be
independent as RR 7.1.1 has it for the declarations of one range (LB 3.6.1.f).

#### What is not independent

Two modules of one revelation are `E-MOD-3` if they publicize

- the same identifier;
- the same bold word as a mode indication, an operator or a module indication;
- firmly related operators of one symbol;
- two priorities of one operator.

The same declaration revealed twice is no conflict (§3.5).

#### Nested clauses and applied indicators

Nested access clauses are nested ranges and follow the Report's identification: an inner declaration hides an outer one.

An applied indicator may identify a declaration through one or more module calls (LB 7.2.2.b).

Operator identification, coercion and balancing inside the enclosed clause are the Report's. A publicized priority
declaration applies there as if declared in the range.

### 4.3 Selective import

#### A list of indicators

**Extension.** LB's accessor sees all that a module reveals. `ACCESS A [ x, y, OPNAME, MODENAME ]` makes only the listed
indicators of `A` visible.

- The list shall name indicators that `A` reveals (`E-MOD-4`).
- Priorities of listed operators come with them.
- A selective import changes nothing in invocation (§3.4): the whole module is invoked.
- In the revelation of a module text, `ACCESS PUB B [ … ]` reveals the listed indicators only.

#### The brackets, and no renaming

A bracketed list after the module indication cannot be confused with an enclosed clause: `ACCESS A (…)` is a closed
clause, and `ACCESS A [ … ]` cannot be a slice because a module indication is no value.

An import has no renaming: an indicator is visible under the spelling its module publicizes. No collision with a
reserved word of the extensions asks for one (Foundation §1.7).

Two modules that publicize one indicator are accessed by nested access clauses, where the inner one hides the outer one
(§4.2).

There is no section 4.4; the sections behind it keep their numbers.

### 4.5 Profiles

#### The profiles of a program and of a module

**PA/68.** A profile is selected for a program and is the profile of its particular program alone; a module is
extended-profile text in every compilation that reads it (Foundation §0.3), and its interface records that.

Access by the profile of the accessor:

| Accessor | Rule |
|---|---|
| extended-profile text (a program of that profile, a module) | ordinary |
| a program of the Report profile | permitted only with a selective import list that names no indicator whose mode contains `PURE PROC` or `FUT` and no `PURE OP`; otherwise `E-MOD-5` |

#### Why a list is asked for

The last rule of the table keeps every qualified mode out of Report-profile text, where the profile's coercion and
identification rules know nothing about them.

---

## 5. Interfaces

### 5.1 Role

Compiling a prelude packet yields, besides its object code, an **interface** of each module it declares: everything
another compilation needs to check and use the module without its source (LB 10.7.2).

LB leaves the notation to the implementation; this section defines PA/68's.

Interfaces are the contract between separately compiled units. The Foundation's static checks (§2, §5, §6) are performed
against them exactly as against declarations in the same packet.

### 5.2 Content

An interface is written in a canonical and deterministic text form (`.pa68i`), which is also embedded in the object file
in a section named `.pa68_exports`. It carries

| Entry | Content |
|---|---|
| header | facility version, baseline manifest version (Foundation §0.2), profile of the unit, compilation options that affect meaning (Foundation §7.5) |
| modes | the mode graph of every publicized mode indication and of every publicized identifier and operator |
| identifiers | spelling, mode, whether a name (variable) or a value |
| operators | symbol, operand modes, result mode, priority for dyadic operators |
| mode indications | spelling and the mode graph node |
| modules | the module indications the module publicizes, with their interfaces |
| contracts | what is known of every pure routine (below) |
| readiness | when the bindings are ready (below) |
| revelation | the interface entries of modules accessed with `PUB`, attributed to their origin, and the modules the module invokes (what LB calls its access algorithms) |
| requirements | the modules accessed, with their interface digests; foreign libraries required (companion document F); the stacks its code needs (below) |
| digest | a hash of the above (LB's unique code, 10.7.2); accessors record it, so a stale object is detected at link time (`E-MOD-9`) |

#### The mode graph

The mode graph is hash-consed, with `PURE PROC` and `FUT` as constructor tags (Foundation §2.13.1). Equivalence across
units is structural (RR 7.3), never by spelling.

#### The contracts

There is a contract for every pure routine value and operation the interface describes, and for every value that holds
or yields one.

| Contract | Meaning |
|---|---|
| `verified` | the compiler checked the module's source against Foundation §6.2 and §6.3, and everything the routine applies as well |
| `verified-over-trusted` | the routine's own text was checked, and something it applies, directly or through others, is trusted |
| `trusted` | taken at the word of a declaration |

No foreign function can be a `verified` value or be applied by one, but for what an accessor hands over as a value.

#### What is `trusted`

- a hole marked `PURE` of companion document F;
- a second name of what such a hole yields, and a value made with it;
- what a variable or another name holds;
- what a routine yields out of a name, or out of a routine, that is handed to it.

A hole marked `PURE` counts so in whatever unit it stands, a unit given for a part of the standard environment included.

#### What has no entry

What has no entry has the contract `none`. A pure routine value that an accessor obtains through such a declaration (a
routine that assigns one to a name it is given) is `trusted` there.

An entry may say less than holds, never more.

#### The readiness

The readiness is the statement that every publicized binding is ready when the invocation's prelude has been elaborated,
and for every publicized `PURE PROC`/`PURE OP` value that it is fully frozen (Foundation §6.2.2).

A module cannot publicize an incomplete recursive closure group.

#### The stacks

The stacks are a line `stack main=KIB task=KIB` of the packet's own stack pragmats. The program's compilation takes it
as one more requirement (§3.4 (9)).

### 5.3 Trust

#### The two contracts

**PA/68.** A `trusted pure` contract is a programmer assertion that the compiler cannot verify. The compiler accepts it
for eligibility decisions (Foundation §5.12, §6.3) and records in every artifact that the program depends on trusted
contracts.

| Artifact | How it records them |
|---|---|
| an interface | by the entries of §5.2, which go on through the modules that access it |
| an object and a program | by the names of the foreign functions taken for pure |

A contract `verified pure` is established by the compiler of the module.

An accessor shall treat the two differently only in reporting. Neither waives initialisation or scope requirements
(Foundation §6.3).

#### Refusals

An attempt to use a routine recorded `none` in a position requiring `PURE PROC` is a mode error (`E-MODE-3`), not a
trust error.

A mismatch between the trust status recorded in an interface and the status the accessor's options allow is `E-MOD-10`:
for example, with an option forbidding trusted contracts in a build.

### 5.4 Imposed interfaces

An interface of an earlier compilation may be **imposed** on the compilation of a module (LB p. 27, 41). The compiler
then

- yields that interface again, so that the module's accessors need no recompilation;
- fails if the module no longer fits it.

---

## 6. Locating modules and composing programs

### 6.1 Base names

LB leaves to the compilation system how a module that no packet at hand declares is found.

The **base name** of a module is its indication with bold letters as lowercase letters and bold digits as digits
(`GRAMPGRAMMAR` → `grampgrammar`).

Interfaces are searched by base name in the search path, trying in order `base.pa68i`, `base.a`, `base.o`, `base.so`.
Archive, object and shared object files are searched for a `.pa68_exports` section.

### 6.2 Search path and module map

The search path is

1. the current working directory;
2. the directories given by `-I` and `-L` options, in command-line order;
3. the installation's library directories.

A **module map** associates indications with another base name, so that one archive may provide several modules. It is
`--modules-map=basename=INDICATION[,INDICATION]…` or `--modules-map-file=file`.

When no interface is found: `E-MOD-2`.

### 6.3 Programs and libraries

The meaning of a collection of packets is that of the particular program in a user task whose user-prelude holds the
module declarations of the prelude packets and nothing else (LB 10.6.2.a, 10.1.1.f).

So the modules of the packets are declared around the particular program and invoked by its access clauses.

The packets of the standard environment are the standard prelude; no module call names them.

#### One particular program, and one module of an indication

Exactly one packet of a program is a particular program (`E-MOD-11` otherwise).

The module indications of a packet shall be absent from the nest they go into (LB 10.6.1.c to e). Two packets of a
program that declare one module indication are `E-MOD-12`.

#### A module in two places of the search path

Where two places of the search path declare the module of a module call, the first is taken, and nothing is told. So a
program's own copy of a library's module stands before the library's.

An interface is taken before a source, wherever the two lie (§10.1).

#### Compatible packets

Packets are compiled separately to object files and combined by the system linker. The toolchain emits the module
requirements as link inputs.

All packets of a program shall be compiled against the same baseline manifest and compatible options (§5.2 header). This
is checked at link time through the digests (`E-MOD-9`).

### 6.4 Holes and egg packets

**PA/68.** LB's holes for ALGOL 68 text are not provided (LB 5.6, 10.6):

- there is no formal hole `NEST "a"` that a **stuffing packet** `EGG "a" = enclosed-clause` fills;
- there is no **definition module packet** `EGG "a" = MODULE …`.

A program is composed of prelude packets and one particular program (§6.3). What LB's top-down composition gives, a text
compiled before the texts it leaves open, is not offered.

`EGG` is therefore no symbol and may be declared as an indication.

`NEST` is the symbol of the formal holes of other languages, which are companion document F's. A hole without a language
indication is a syntax error.

---

## 7. The Foundation's extensions

LB defines the facility for the Report's language. These are the rules the extensions of the Foundation need; they add
to LB and take nothing of it back.

### 7.1 Deterministic bodies and pure routine texts

An access clause inside a deterministic body or a pure routine text (Foundation §5, §6) shall invoke nothing. Every
module of its revelation is invoked in its nest outside that body or text, else `E-EFF-9`.

Whether it is, is seen from the text: §3.4 (3).

#### An access clause after `ASYNC`

The clause after `ASYNC` is a deterministic body, all of it (Foundation §5.8). An access clause there is refused with
`E-EFF-9` where it invokes a module, and otherwise yields the value of its enclosed clause, as everywhere (§4.1).

#### What an invocation outside declares

What an invocation outside a body declares is for the body what a declaration of an enclosing range is:

- a publicized shareable value may be captured (C1);
- a publicized variable is captured by value (C2);
- a routine or operator comes under Foundation §5.3 and §6.2 as one of the program does.

### 7.2 The standard environment is no module

No access clause names `STANDARD` or `GA68` (`E-MOD-18`): what they declare is seen everywhere.

`JIT` may be named; such an access invokes nothing. It is the host of the interactive engine that the compiler's own
sources access; the bootstrap compiler has a module of that name.

### 7.3 Bold words of different kinds hide each other

Bold words of one spelling and of different kinds are not independent (RR 7.1.1, 7.2.1); in one range they are
`E-SYN-39`.

- A mode indication, an operator or a priority declared in a range hides a module of the same bold word around that
  range. An access clause in the range that names it is `E-MOD-19`.
- A module declared in a range hides a mode of an outer range likewise.

#### What a revelation reveals

A mode indication, an operator or a priority that a revelation reveals hides such a module too. What it reveals forms a
range around its clause, and its declarations apply there as if declared in that range (§4.2).

An access clause inside that names a module of that word around is `E-MOD-19`.

### 7.4 What counts as a standard facility

A module's declarations are no standard facilities. Only the packets of the standard environment are exempt from the
rules of Foundation §5.3 and §6.2, their facilities being bound statically (Foundation §5.12).

These are the packets *given* to the compilation as the standard environment (`--standard`, or the installation's own)
that declare the modules `STANDARD`, `GA68` and `JIT`.

| Packet | Outcome |
|---|---|
| it declares one of the three and is given otherwise | refused, `E-MOD-16` |
| it is given as the standard environment and declares none of them | refused, `E-MOD-17` |
| a file found for an access | never one of them (§10.11) |

### 7.5 Report parallelism

Access clauses in the constituents of a parallel clause (Foundation §4.4) invoke each for itself (§3.4 (4)); no
invocation waits for another.

A publicized variable of an invocation that several constituents are inside of is a shared location.

### 7.6 Futures

A future created during an invocation has the scope the Foundation gives it (Foundation §2.13.8, §8). One that holds
something of the invocation cannot leave the access clause (§3.4 (5)).

A postlude may await futures and join parallel clauses it starts.

### 7.7 Failures and cancellation

§3.4 (7).

### 7.8 Transput

Preludes and postludes may perform transput (Foundation §3.8); the standard files are open during both.

### 7.9 Program structure

Module declarations stand in the user-prelude of the user task (§6.3; Foundation §4.9). A module may not introduce a
second user task or a system task.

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
| `E-MOD-14` | an access clause that invokes a module where the implementation cannot let it (§10); no rule of the facility |
| `E-MOD-15` | a module declaration where the implementation cannot take it (§10): declared in a range where no access clause invokes (a session, a module compiled for itself); no rule of the facility |
| `E-MOD-23` | units whose records disagree on the manifest version or the memory-model mode; `spec/observability.md` O-4.2 defines it |
| `E-LEX-1` | retired by Foundation Amendment 6 |
| `E-EFF-9` | an access clause that invokes a module inside a deterministic body or a pure routine text |
| `F-scope` | the yield of an access clause is newer in scope than the clause's environ (§3.4 (5)) |

---

## 9. Bootstrap subset

The stage-0 compiler is compiled by GNU Algol 68 (`doc/bootstrap.md`). The following part of this facility is what ga68
implements, and is therefore all that bootstrap sources use.

### 9.1 What ga68 implements of it

- `MODULE X = [ACCESS A, B] DEF … [POSTLUDE …] FED` as the whole of a source file;
- `PUB` on declarations;
- `ACCESS A, B` before an enclosed clause;
- `ACCESS PUB B` in a module's revelation.

ga68 wants a prelude to end with a unit: write `SKIP` after a declaration-only prelude.

Bootstrap sources access modules in the revelation of each module text and around each particular program only. There
the invocation of §3.4 and one elaboration per program are the same thing.

### 9.2 What ga68 does otherwise

ga68 reserves the module words whenever its `gnu68` dialect is selected (its default), which the bootstrap build uses.

A module indication and a mode indication of the same bold word clash there as in §2.

ga68 does not reveal the modes an interface mentions. Bootstrap sources that need an indication from another module's
interface mode access that module explicitly: for example a `DIAGNOSTIC` from module `LEXER` used by module
`NEUTRALIZE`'s interface.

#### Exports and the search

Exports live in an object-file section named `.a68_exports`.

An accessed module is found by its lowercase base name as `base.m68`, `libbase.so`, `libbase.a` or `base.o`, in that order
in each directory. The directories are those of `-I` and `-L`, then ga68's own and the system's, the current one last.

ga68 offers `-fmodules-map` and `-fmodules-map-file`.

### 9.3 What bootstrap sources do not use

- module declarations inside a range, joined module definitions, `PUB MODULE`;
- access clauses that invoke inside a program, postludes, `fin` and the pragmat that makes `stop` revoke: GNU Algol 68
  elaborates a module once, before the program;
- import lists, profiles, trust and readiness entries;
- `.pa68i` files and the digests of §5.2.

---

## 10. Implementation status

### 10.1 Separate compilation

A prelude packet of one module is compiled for linking (`pa68c --module`, `pa68nc -c`, `pa68cc -c`) into an object and
an interface `base.pa68i` beside it. The interface has

1. a header;
2. the declarations packet: a module text of the declarations other compilations need;
3. the packet's source.

#### What the header says

- the format, the compiler, the engine and target, the standard environment's fingerprint, the profile;
- the record of its object (`spec/observability.md` O-4.2);
- the module, its key, the packet's file, the object, the digest;
- the interfaces it requires with their digests;
- how many values it has;
- the libraries it links;
- what its object uses of the standard environment.

#### Which declarations are carried, and how their places are counted

An interface carries the publicized declarations, and the private ones that their carried texts apply. Carried as texts
are

- the routines the optimiser may put in place or copy;
- identities whose source is a denotation or an identifier;
- holes onto a C function, so that an accessor calls the function itself;
- holes onto a C object's address, also in a cast or a closed clause;
- modes and priorities.

Every other value is a hole `NEST PA68 "@pK ..."`, K its place in the object.

The definitions of values are counted in the order of the text, publicized or not, whatever commas join them. An
accessor counts them by the same rule and refuses an interface that has another number (`E-IR-100`).

#### How a carried declaration is written

A hole stands under the declarer of its declaration. A declaration without a declarer stands under its source's mode:

| Declaration | Whose mode |
|---|---|
| `PROC f = (INT x) INT: ...`, and a procedure variable | the routine text's |
| a second name of a routine | the coercion pass's |

The declarations are written where the source has them, so that positions are the source's.

Comments are not carried. A Markdown document's fence lines are, and such a packet is read as Markdown.

#### Interface before source, and who reads what

The finder takes an interface `base.pa68i` before a source `base.a68` or `base.a68.md`, wherever on the search path each
lies.

So the program's directory, which comes before `-I`, may hold the sources, and a directory given with `-I` their objects
and interfaces.

An interface that is older than its source is the build's affair, as an object is. One that does not fit what it
requires is told by the digests (`E-MOD-9`).

A compiled engine reads the declarations and links the object. The reference interpreter and the sessions run the source
that the interface holds.

The standard environment stays in every program's compilation and object.

#### What the digest and the `abi` line cover

The digest covers what an accessor compiles and where it stands:

- the header's facts;
- the packet's file as seen from the interface's directory;
- the declarations, with the blanks at the ends of their lines and the lines behind their last text left out.

The `abi` line is a hash of the interface's format, the compiler's version and the runtime's header.

The record is not covered. What an accessor's compilation takes from it, the engine, the profile and the checks, stands in
lines of its own.

#### What changes the digest, and what a failure names

A change of the private part that moves no carried text leaves it, and an accessor compiled before links with the new
object.

A change that moves a carried text changes it: a line inserted above it, a blank or a comment before one of its tokens
on its line. The accessors are compiled again (`E-MOD-9` at the link).

The reason: a failure inside a carried text that an accessor put in place names the place the source has.

A failure in a module's object names the module's file as the program found it: the object takes its units' names from
the program (`pa68n_KEY`).

#### Scopes and ages

A routine or an operator whose text is not carried is a hole with the scope of its value.

| Word | Scope |
|---|---|
| `scope0` | the primal scope |
| `scope1` | the module's invocation: it applies what that invocation declares |
| `scope2` | no newer than the module's invocation, asked at run time: it applies what an accessed module declares, or is one of several values |

A module compiled separately takes the age of the clause that invokes it, as in the whole program (LB 3.6.2.c). What it
hands on and a variable older than the clause keeps is `F-scope` at the assignation.

#### Refusals

A module compiled separately has the static form only (§10.3). An access clause that would invoke it elsewhere than once
in the particular program is `E-MOD-14`.

| What | Code |
|---|---|
| an interface that the compilation cannot use | `E-MOD-20` |
| a declaration that an interface cannot describe | `E-MOD-21` |
| objects that do not belong together, at compile time from the requirements, at the link by the digest's symbol | `E-MOD-9` |
| an object made under another manifest version or memory-model mode, at compile time from its interface, at the link from its record | `E-MOD-23` |
| a missing object | `E-MOD-2` |

#### The checks

The checks of a module compiled separately are its compilation's, wherever its code runs: the command line's, with its
own pragmats applied. The interface says them in a header line `checks N`, which the digest covers.

An accessor takes them for every operation of the module's text:

- in the module's object;
- in the runtime's helpers that code calls;
- in a routine of it the optimiser puts in place;
- in a plain bound of a mode it declares.

That holds on every engine; the reference interpreter and the sessions run the source under them. The pragmats of such a
module's text are not the accessor's.

#### The contracts

The contracts of §5.2 are header lines `pure @pK MARK NAME`, K the place of the declaration, and the digest covers them.

The foreign functions an object takes for pure are lines `pa68 trusts NAME` of its section `.pa68`.

#### What is not there

- the stack form across objects: a module compiled separately and invoked in a routine;
- a module that a module compiled separately publicizes;
- the library installed as objects;
- interfaces in the objects (`.pa68_exports`), archives and the module map;
- imposed interfaces;
- the positions of a carried text read from the module's object, so that a change that moves a carried text need not
  change the digest.

### 10.2 Programs as wholes

PA/68 compiles a program as a whole. Every accessed module is given to the compiler as a prelude packet or found by its
name (§10.11), as a source or as an interface (§10.1).

1. The units stand in dependency order, the standard prelude first.
2. They are lexed with one symbol table, and skeletoned and parsed in parallel (`DPAR FOR`).
3. They are linked into one program before analysis, so that one analysis sees every declaration
   (`src/syntax/compilation.a68`).

### 10.3 Invocation

A module is invoked by the access clause that §3.4 names, in the order of §3.4 (2), and revoked when the enclosed clause
of that access clause has yielded.

Its postlude is elaborated then, and not after a jump out of the clause, a jump to `stop` or a failure. `fin` and the
pragmat `PR stop: revoke PR` are there (§3.4 (8)).

A module that no access clause invokes is never elaborated (it is compiled all the same).

#### Where an access clause invokes

An access clause invokes wherever it stands (§3.4 (4)):

- in a routine text at every call;
- in a loop at every turn;
- behind a label again after a jump;
- in the text of a module.

A module may be invoked by several access clauses of a program. Every invocation has storage of its own, and recursion
gives invocations inside one another.

#### The two forms of a module

The implementation chooses one for each module in a compilation.

| The module is invoked | Form |
|---|---|
| once, by an access clause of the particular program that is elaborated once | its storage is laid out for the run, and its routines are called directly (the **static form**) |
| otherwise | it is elaborated by a routine at every invocation, and its accessors take what it declares from that invocation (the **stack form**) |

#### How the forms differ

In what a program can see they differ in two things. One is the scopes of the invocations of a clause (§11): laid out
for the run they have one scope, on the stack each is newer than the last.

The other shows behind a jump to `fin`, for a module without a postlude. In the static form it is there until the
program's end, and a routine of it that C calls runs (Companion F §4.5).

Otherwise only the cost shows, and an access clause around the program is the cheap one.

#### Where an access clause cannot invoke

An access clause in one of these places is `E-MOD-14`, which says where the clause stands:

- an access clause that invokes and stands in the text of a constituent of a parallel clause, also where a loop, a
  routine text or a label stands between;
- one that stands directly in a format text or in a bound.

Inside a deterministic body and a pure routine text the refusal is the facility's own (§7; `E-EFF-9`).

#### The remedies

The remedy is an access clause around the constituent, the format text or the bound, or a routine that holds the clause.

A routine with an access clause may be called in every constituent of a parallel clause. The constituents take turns,
and what each invokes, revokes and leaves behind by a jump is kept apart.

In a format text or a bound, a routine text, a loop or a label between is enough. The clause is then elaborated in that
routine, at every turn of that loop or behind that label, as any other.

#### Modes with a bound that is a routine

The rule is about a mode of a module that is elaborated at every invocation.

The mode has a bound that is elaborated as a routine of its own: one that declares, loops, generates locally, holds a
routine text or applies its own mode again.

| Where the mode is applied | |
|---|---|
| in that module's text | it is at hand |
| in the access clauses that invoke that module | it is at hand: the module hands them the bound's routine |
| in the text of another module that is elaborated at every invocation | it is not at hand: `E-MOD-14` |

### 10.4 Scopes

The requirement of §3.4 (5) is checked for both forms of a module: what a module declares is of the environ of the
invocation.

A name or a routine of it that the access clause would yield is `F-scope`, and the compiler says so where it sees it
(`W-scope`).

Where the module's storage is laid out for the run this is the letter of LB only: the storage lives for the run, and
nothing dangles.

#### Between the invocations of one clause

Laid out for the run, the modules one access clause invokes, those its heads invoke included, have one scope (LB
3.6.2.c, p. 34). A routine or a name of one may be kept by another.

On the stack each invocation is newer than those before it, and a module is newer than the modules it accesses.

So a routine or a name of the newer one that is assigned to a variable of the older one is `F-scope` at the assignation.
This is a deviation from LB (§11).

The compiler does not tell the invocations of one clause apart and gives no warning there.

#### A routine text over the modules alone

The rule is about a routine text in the enclosed clause of an access clause. Of what is newer than the clause, it
applies only what the clause's modules declare.

It has the scope of the newest invocation among the modules whose declarations it applies (LB 3.6.2.a). It may be kept
in a variable of that module and called by its postlude.

#### Such a text and the stack form

Where the module is elaborated at every invocation, the routine takes what it applies of the modules by value, as a
frozen pure text does.

So it does not reach through the enclosed clause, which has ended when the postlude runs.

A mode whose bound is a plain unit is elaborated where the mode is applied. A text that applies it takes along what the
bound applies.

#### A text that cannot outlive the enclosed clause

A text that cannot outlive the enclosed clause stays the routine over the frames around it. Such a text is

- only called where it is declared;
- handed to a routine that only calls it;
- kept by a variable of the enclosed clause that is only called;
- a text inside a deterministic body there.

#### Stricter than §3.4 (5) in one case

The case is that of a routine text over the modules alone in the text of a module that is elaborated at every
invocation.

Over what that module, or a module around it, takes from an accessed module that is elaborated at every invocation too,
it has the scope of the invocation of the innermost module in whose text it stands.

#### Format texts

What is said above is for routine texts; for format texts it is not implemented. A format text over what the modules of
an access clause declare has the scope of the place it stands in.

So kept by a module that is elaborated at every invocation it is `F-scope`, where the static form runs it. LB gives a
format text the scope of its necessary environ.

#### A text over another module of the static form

The rule is about a routine text or a format in a module's text over what another module of the static form declares,
and nothing of its own module.

- It has the scope of that other module.
- Over what several others declare, it has the scope of the newest of them.

That holds for a text in a module that is elaborated at every invocation too, a module of a range included, over what
modules of the static form declare.

### 10.5 `fin`

#### In a deterministic body or a pure routine text

A jump to `fin` there is `E-CAP-3`, as one to `stop` is. Both are labels of the standard environment, declared outside
every body, and rule C4 of Foundation §5.3.1 refuses a jump to any label declared outside.

So the postludes pending are elaborated by a jump of the program's own flow only.

#### What has ended behind it

A jump to `fin`, or to `stop` where it revokes, terminates the elaboration of the whole particular program: `fin` is a
label of the standard environment (RR 5.4.4.2). The postludes pending are elaborated behind it.

While they are, every environ of the particular program has ended but those of the modules not yet revoked and those the
postludes make.

#### What fails behind it

- A routine that a file calls over an ended environ: `F-scope` where it is called.
- A jump to a label of such an environ: `F-scope` at the jump, since its clause is no longer being elaborated.

Of the constituents of parallel clauses only the one that jumped and those made since run again.

What C calls is judged by the text that the routine stands in (Companion F §4.5). It runs where that is a module not yet
revoked, and yields its pending value else.

#### What stays as it is

A plain call of a routine over such an environ, and the names of its storage: a module on the stack may need the
program's frames around it, and nothing is given back.

The normal end of the program, and a `stop` that does not revoke, elaborate no postlude through this path.

#### Inside a postlude, and in a constituent of a parallel clause

A jump to `fin` inside a postlude terminates what it is in, the revocation too: it begins anew there, and what the
revocation had made so far has ended with the rest.

A jump to `fin` in a constituent revokes what the other constituents have invoked and not yet revoked as well, the
newest invocation first. The constituents of a parallel clause of the Report are of one task (§3.4 (8)).

### 10.6 Sessions and modules compiled for themselves

The interactive engine elaborates every module when it first appears, before the input that brought it, and keeps it for
the session. Access clauses invoke nothing there.

The postludes are elaborated at the end of the session, the newest module first.

Where the last packet given is itself a module (a module compiled for itself; the runtime core), every module is elaborated
once too and access clauses invoke nothing. No postlude is elaborated there.

#### Inputs, and the modules they access

The inputs of the interactive engine are no packets. For the user they are one serial clause, an input seeing what the
inputs before it declare.

`pa68i` writes each input as a module of its own in a unit of its own. Such a unit's range stays open for the inputs
behind it and for the program, with all it declares.

A module that an input accesses is a module as everywhere: what it publicizes is seen in the access clause that names
it, not in the inputs that follow (`tests/repl/modules.in`).

### 10.7 Module declarations in ranges

A module is declared in a packet of its own or in any range: in the program, in a routine, in a loop, in the prelude of
another module.

Its definitions are joined as in any declaration (`MODULE A = DEF … FED, B = DEF … FED`).

#### Which range

The ranges are the Report's.

| Declared in | Seen in |
|---|---|
| the enquiry clause of a choice clause | its parts too |
| the WHILE part of a loop | the DO part too |
| a prelude | the postlude too; the head of a module text lies outside its prelude |

#### Which module a call names

A module indication is identified like any indicator. A module call names the module declared in the nearest range
around it, else the module of a packet.

So a module of a range hides a packet's module of the same indication.

#### Before the declaration

A declaration is seen in the whole of its range. So an access clause may stand before the declaration, and one module of
a range may call another in its head.

Seen is not made: a module of a range is made where its definition is elaborated.

An access clause that invokes it before that fails: `F-undefined-value`, naming the module. The compiler warns where it
sees it (`W-before`).

So the clause stands where it is elaborated behind the definition, for instance in a routine called there.

#### Calls in heads, and calls that are not tested

The failure is the same where the clause invokes the module through the head of a module it invokes. LB 3.6.2.b applies
the call in the head there, and the failure is positioned at that call.

A call of a module that the clause finds invoked in its nest applies nothing of the declaration (LB 3.6.2.d) and is not
tested.

#### When a call is tested

Each call is tested where LB 3.6.2.b takes its indication, in the search for the first uninvoked module.

That is behind the invocations of the modules that search came to before it, and before those that its own module's head
invokes.

So in `ACCESS A, B` with `B` not made yet, the prelude of `A` runs before the failure, and a jump out of it leaves `B`
untested.

#### Refusals

| What | Code |
|---|---|
| two modules of one indication in a range | `E-MOD-12` |
| a call that no range around it and no packet answers | `E-MOD-2` |
| a module indication beside a mode indication or an operator of the same bold word in one range (§2) | `E-SYN-39` |
| a cycle among the heads of the modules of ranges (§3.5) | `E-MOD-8` |
| not implemented: a module declared in a range in a session of the interactive engine or in a module compiled for itself, where no access clause invokes | `E-MOD-15` |

The head of a module declared inside a module's text may call that module, also with `PUB`. No head may call its own
module (§3.5).

#### Its environ and its scopes

The text of a module declared in a range is elaborated in the environ of its declaration, anew at every invocation:
always the second form of §10.3.

It applies what the ranges around it declare. Declared inside the text of a module, that is what that module declares,
of the invocation it is elaborated in.

A routine of a module declared in a range that applies nothing but what those ranges declare has their scope and may
leave the access clause. What the module declares itself has the scope of the invocation.

#### A routine text with an access clause of such a module

Let a routine text *R* hold an access clause that invokes a module *M* of a range, or invokes it through the head of a
module that the clause calls (LB 3.6.2.b).

*R* needs the range that declares *M* and cannot leave it (`F-scope`).

If the head of a module around reveals *M*, the module in whose text *R* stands takes *M* from whoever invokes it.

*R* is then of the invocation of the module whose text it is, as a routine text is that applies an identifier that
module takes.

But where *M* is declared in a packet laid out for the run, nothing is handed on, and *R* keeps the scope it has without
the clause.

#### `PUB MODULE`

A module declared with `PUB` in the prelude of a module is publicized like any other indicator of that prelude
(`PUB MODULE Counter = DEF … FED`).

Whoever accesses the outer module may access it, in the enclosed clause of an access clause and behind a head (with
`ACCESS PUB` in a head the accessors of that module too).

#### What an access of it makes, and its lifetimes

Every access clause of a publicized module invokes it anew, in the invocation of the outer module that the clause stands
in.

What the publicized module publicizes itself comes with an access of *it*, not of the outer module.

The lifetimes of a publicized module are those of a module declared inside a module's text. What it declares is of its
invocation. A routine of it that applies only the outer module's declarations is of the outer invocation.

#### Which one is seen

- A module that the accessor's own ranges declare hides it.
- In a chain of revelations (`ACCESS A ACCESS B (…)`) the later one is the inner range.
- Two modules of one revelation are `E-MOD-3` if they publicize one module indication, or one a module and the other a
  mode indication or an operator of one bold word.

#### `PUB` elsewhere

`PUB` before the module of a packet publicizes nothing and is told (`E-MOD-7`).

`PUB` before any other declaration that is not in a module prelude's own range is told too (`E-MOD-7`): in the
particular program, in a routine text, in a clause inside a prelude, in a postlude.

### 10.8 The Report profile

A program read with `--report` is read with the facility disabled (§1). Its words are no reserved words there, and such
a program accesses no module (`spec/manifest.md` section 5).

### 10.9 Not implemented otherwise

- selective import (§4.3), which release 1.0 is to have;
- imposed interfaces (§5.4), the module map (§6.2): neither in release 1.0;
- the diagnostics `E-MOD-4`, `E-MOD-5` and `E-MOD-10`.

`E-MOD-6` and `E-MOD-11` are issued, and so is the Foundation's `E-SYN-54` for a label or a completer in a prelude or a
postlude.

### 10.10 Visibility

§3.2, §3.5 and §4.2 are implemented for every pass (`src/syntax/compilation.a68`, `src/sema/ident.a68`,
`src/sema/modes.a68`).

#### What an accessor sees

An accessor sees what a module publicizes, and what the modules reveal that its revelation calls with `PUB`.

The accessor sees them in a range that the revelation opens around its controlled clause; for the revelation of a module
text, around the prelude.

- A declaration revealed by two ways is one. Two that are not independent are `E-MOD-3`.
- Nested access clauses are nested ranges.
- One `PUB` marks one declaration with its joined definitions.
- A prelude may end with a declaration.

#### What is refused, and what is seen of the standard environment

- `PUB` in the revelation of an access clause is `E-MOD-7`.
- A module indication declared by two packets is `E-MOD-12`.
- A module given with a program and named by no access clause is declared and not seen.

The packets of the standard environment are ranges around the program: the standard prelude lies around it.

A unit outside the standard environment sees of them what is publicized (`tests/mod/visible.a68` and the refusals beside
it).

#### Pragmats

A pragmat may stand before any symbol of an access clause, a module text or a priority declaration (RR 9.1.1.f) and
changes nothing (RR 9.2). What the link reads of the tokens before the parse passes over it.

#### What the parser reads, and a call that is hidden

The operators a revelation brings, their priorities and its modes follow the same ranges. What a revelation reveals lies
around the range of its own clause, also where the clause is a parallel one (`PAR`, `DPAR`, `DPAR FOR`).

A call that a bold word of another kind hides (§7, `E-MOD-19`) is refused by the identification.

For the parser it names the module it would name if nothing hid it, so that the text is read as written and the refusal
is the first thing told.

### 10.11 Locating modules

Since programs are compiled as wholes, what §6 says of interfaces holds of sources. A module that a unit accesses and
that no packet given declares is searched by its base name (§6.1) as `base.a68` or `base.a68.md`.

The file is taken when it declares the module. A file of that name which holds something else is passed over.

#### The search path

The search path is that of §6.2 with two additions that a compilation from sources needs, (2) and (4):

1. the working directory;
2. the directory of the particular program;
3. the `-I` and `-L` directories, in command-line order;
4. the directories of the environment variable `PA68_LIB`;
5. the installation's library: the directory `lib` beside the directory of each prelude packet.

#### A module found, and what is told

A module found is PA/68 text. It is placed before the first packet that accesses it and after the modules it accesses
itself.

- `E-MOD-2`: a module for which no such file is found, with the directories searched.
- `E-MOD-8`: an access that closes a cycle among the modules found.

Packets given by name keep their order and are not checked for cycles. An access inside the text of the module it names
closes none (§3.5).

#### No file for the standard environment

No file is searched under the indications `STANDARD`, `GA68` and `JIT`: `E-MOD-2`, saying so.

The packets of the standard environment are taken on trust: the rules of §7 do not hold for them, and only they have
intrinsics.

So they are the packets given to the tool, and a file that merely lies on the path is not one.

### 10.12 Modules and the deterministic extensions

What §7.1 says of an invocation outside is implemented.

Inside a pure routine text or a deterministic body, a publicized variable, routine or operator of a module comes under
Foundation §5.3 and §6.2 exactly as a declaration of the particular program does.

So does everything a module's own routine texts apply.

Only the packets that define the standard environment (the modules `STANDARD`, `GA68` and `JIT`) are exempt.

---

## 11. This document and Lindsey and Boom

| Place | Kind | What |
|---|---|---|
| §1.3 | PA/68 | the words of the facility are reserved only where the facility is enabled (the Foundation's obligation to the Report profile); LB adds them to the Report's symbols |
| §3.2, §7 | PA/68 | purity, shared locations, futures, deterministic bodies: rules for what LB's language does not have |
| §2, §3.2, §3.3 | PA/68 | a label or a completer directly in a prelude or a postlude, which LB's syntax does not produce, is refused with a code of the Foundation (Foundation §4.10, `E-SYN-54`); a clause or a routine text in either keeps the Report's |
| §3.4 (7) | PA/68 | failures and cancellation elaborate no postlude |
| §3.4 (8) | Extension | an end of the program that revokes: the label `fin`, and `stop` itself where the particular program specifies it with `PR stop: revoke PR` |
| §3.4 (5), §10 | PA/68 | the scopes of the invocations of one clause, where the modules are elaborated at every invocation (11.1) |
| §3.5 | PA/68 | a cycle among revelations is an error at compile time; LB leaves it without a meaning |
| §4.3 | Extension | selective import |
| §4.5, §5.3 | PA/68 | profiles; contracts and trust in interfaces |
| §5, §6.1, §6.2 | implementation matter | the notation of interfaces and the finding of modules, which LB leaves to the compilation system |
| §6.3 | PA/68 | a module indication declared twice is an error with a code |
| §5.4 | LB, not implemented | imposed interfaces |
| §6.4, §1.3, §2 | PA/68, less than LB | holes for ALGOL 68 text, stuffing packets and definition module packets are not provided; `EGG` is no symbol |

### 11.1 The scopes of the invocations of one clause

Where the modules are elaborated at every invocation, the modules one access clause invokes (those its heads invoke
included) are not of one scope: each is newer than those before it.

LB 3.6.2.c gives the invocations of one clause one scope (p. 34).

#### Why the order

Each invocation lives in the frames of the continuation before it. A routine or a name of a newer one kept by an older
one would outlive its storage: memory safety needs the order.

Laid out for the run, they have one scope as in LB.

#### A line elsewhere

The form a module takes is decided by the whole program. One access clause elsewhere that invokes the module where it is
not elaborated once (in a routine, say) puts it and the modules invoked with it on the stack.

So a line elsewhere can make `F-scope` of a program that the static form runs.
