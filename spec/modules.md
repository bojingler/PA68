# Separate Compilation and Modules — Parallel ALGOL-68 (“PA/68”)

## Companion document M, Draft 1 (2026-11-04)

**Status:** Draft of the module facility referred to by Foundation §4.10. Normative once adopted; implementation-facility material, not Report language.

### Reading conventions

* “Foundation §n” refers to the Foundation Specification, Release 1.3.1. “RR” refers to the Revised Report in the edition pinned by Foundation §0.2.
* Code uses UPPER stropping. Grammar is schematic in the style of Foundation §1.6; the implementation integrates it with the Report's phrase structure.
* `E-MOD-n` are normative diagnostic codes; wording is not normative.

---

## 1. Purpose and position

### 1.1 Purpose

The Report names independent compilation as a design aim (RR 0.1.4.3) but defines no module facility. PA/68 provides one so that the compiler, the runtime and user libraries can be written as separately compiled units with checked interfaces. The facility is an **implementation facility outside the Report** (Foundation §4.10). It is available in both profiles.

### 1.2 Compatibility obligation

1. A complete Report-profile program text compiled with the module facility disabled has exactly its Report meaning. The facility reserves no bold word in that mode.
2. With the facility enabled, the bold words `MODULE`, `DEF`, `FED`, `PUB`, `POSTLUDE`, `ACCESS` and `NEST` are reserved in every unit. Enabling the facility is an explicit compilation option recorded in artifacts (Foundation §0.3); a program that uses one of these words as an indicant is then rejected with `E-MOD-1`, never reinterpreted. Nothing here changes the meaning of a program that compiles in both modes.
3. The surface syntax follows the Lindsey–Boom modules proposal as implemented by GNU Algol 68, so that the bootstrap compiler (`doc/bootstrap.md`) needs no rewriting of module text (decision D9).

### 1.3 Terms

**Packet** — the text of one source file; the unit of separate compilation. **Particular-program packet** — a packet whose text is a particular program (RR 10.1.1.g), optionally preceded by access clauses. **Prelude packet** — a packet whose text is one module definition. **Program** — a collection of packets with exactly one particular-program packet, all compatible (§6). **Library** — a collection of prelude packets. **Interface description** — the checked summary of a module's publicised definitions (§5).

---

## 2. Syntax

```text
packet              ::= { pragmat } ( particular-program-packet | prelude-packet )
particular-program-packet ::= { access-prefix } particular-program
prelude-packet      ::= module-definition
module-definition   ::= MODULE module-indicant "=" { access-prefix } module-text
access-prefix       ::= ACCESS access-list
module-text         ::= DEF prelude [ POSTLUDE postlude ] FED
prelude             ::= restricted-serial-clause            -- void, strong; §3.2
postlude            ::= unit { ";" unit }                    -- void, strong; §3.3
access-clause       ::= ACCESS access-list enclosed-clause   -- a unit; §4
access-list         ::= access-item { "," access-item }
access-item         ::= [ PUB ] module-indicant [ "[" import-list "]" ]
import-list         ::= import { "," import }
import              ::= indication [ AS indication ]         -- selective import and renaming; §4.4
publicised-declaration ::= PUB declaration                   -- only in a prelude; §3.2
module-indicant     ::= bold-TAG
```

* A `module-indicant` is a bold word (RR 9.4.2.1), distinct from mode and operator indications by position only; `MODE JSON = …` and `MODULE JSON = …` may coexist.
* `AS` is a **contextual bold word**: it is recognised only inside an `import-list`, where no indicant can occur in that position, and remains an ordinary indicant elsewhere. The same device is used for language indicants in formal holes (companion document F). No new word is reserved in the Report profile by this facility beyond §1.2(2).
* Formal holes (`NEST …`) are units of the module facility reserved for communication with other languages; their syntax and semantics are specified in companion document F.

---

## 3. Modules

### 3.1 Module definition

A prelude packet defines exactly one module. The module text is ascribed to the module indicant. The indicant is the module's name for access clauses, interface lookup (§6) and diagnostics.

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

The prelude is a **restricted serial clause** in a void strong position:

* it consists of declarations and units, and, as every serial clause (RR 3.2.1), ends with a unit — a prelude consisting of declarations only shall end with `SKIP`;
* it shall contain no label and no completer (`EXIT`); a jump out of the prelude is rejected (`E-MOD-6`);
* every declaration in it may be prefixed by `PUB`, which **publicises** the declared indications: identifiers, mode indications, operators and priorities. Within one declaration `PUB` applies to every indication it declares;
* an access clause may occur in the prelude as a unit or enclose a part of it; declarations inside such a controlled clause are not publicisable (`E-MOD-7`);
* a prelude may contain `PAR` clauses and create futures; its publicised values are ready in the sense of Foundation §5.3.2a when activation completes (§3.4).

Publicising an identifier publicises the **name or value ascribed to it**, with its mode. A publicised variable is a shared location (Foundation §4.4.4: potentially shared if any parallel clause exists in the program). A publicised routine value that is a `PURE PROC` or `PURE OP` has a frozen environment (Foundation §6.2.2); its captured values are the module's prelude values at the moment of its creation.

### 3.3 The postlude

The postlude is a serial clause in a void strong position consisting of units only: no declarations, no labels, no access clauses (`E-MOD-6`). It may apply every indication of the prelude, publicised or not.

### 3.4 Activation and revocation

**Activation** of a module elaborates its prelude once, in the environ of the library prelude extended by the modules the module itself accesses. Elaboration order:

1. A module is activated at most once per program.
2. A module is activated when the **first** access clause naming it is elaborated. Within one access list, items are activated in textual order; a module's own access prefix is activated, in textual order, before its prelude begins.
3. Access clauses elaborated in a parallel clause activate modules in some merged order (Foundation §4.4.3); activation itself is an inseparable action (I6 analogue) and a second access clause naming a module that is being activated by another task waits for that activation to complete. Programs whose result depends on which of several concurrent first accesses activates first are category 2 (Foundation §10.4).
4. A later access clause naming an already activated module only makes its publicised indications visible in the controlled clause. Modules are not classes; there is one instance of each module's storage per program.

**Revocation** elaborates the postlude. PA/68 fixes the moment precisely:

5. Postludes are elaborated by the user task after the particular program has completed, normally or by a jump to `stop` (RR 10.5.2), and **before** the particular postlude locks the standard files. Postludes run in the **reverse order of activation**.
6. A postlude may await futures and join parallel clauses it starts; it is Report code (Foundation §8.8). Futures created anywhere in the program that are still unobserved when the last postlude completes are cancelled or abandoned under Foundation §8.9.
7. On a **program failure** (Foundation §8.8) no postlude is elaborated: the runtime terminates all tasks, completes pending standard output and ends the program. A failure inside a postlude is a program failure.
8. A module that was never activated has no postlude elaboration.

### 3.5 Modules accessing modules and re-export

A module definition may be prefixed by access clauses: `MODULE A = ACCESS B, C DEF … FED`. The publicised indications of `B` and `C` are visible in `A`'s prelude and postlude but **not** to units accessing `A`, unless the access item is marked `PUB`: `ACCESS PUB B` re-exports every publicised indication of `B` through `A`, with `B`'s interface entries (profile, trust, readiness) unchanged. Selective re-export uses an import list: `ACCESS PUB B [ json string, JSONVAL ]`.

Access graphs shall be acyclic; a cycle is `E-MOD-8`.

---

## 4. Access clauses

### 4.1 Form and value

`ACCESS access-list enclosed-clause` is a unit. It makes the publicised indications of the listed modules visible in the **controlled clause**, which is any enclosed clause (closed, collateral, conditional, case, loop). The access clause yields the value of the controlled clause; the strength and required mode of the access clause's position are those of the controlled clause (coercions pass into the enclosed clause as RR 6 prescribes).

### 4.2 Identification

The publicised indications of the modules in one access list form **one range** enclosing the controlled clause. Two modules of the same list publicising the same identifier, the same mode indication, or an operator with the same symbol and operand modes that the Report would consider non-independent (RR 4.5) are rejected: `E-MOD-3`. Nested access clauses (`ACCESS A ACCESS B …`) form nested ranges and follow the Report's identification rules: an inner declaration hides an outer one.

Operator identification, coercion and balancing inside the controlled clause are the Report's. A publicised priority declaration applies in the controlled clause as if declared in its enclosing range.

### 4.3 Selective import

`ACCESS A [ x, y, OPNAME, MODENAME ]` makes only the listed indications of `A` visible. The list shall name publicised indications of `A` (`E-MOD-4`). Priorities of listed operators are imported with them. Selective import does not change activation (§3.4): the whole module is activated.

### 4.4 Renaming and lexical collisions

An import `OLD AS NEW` makes `A`'s indication `OLD` visible under the spelling `NEW`. Only the spelling changes: modes remain equivalent under RR 7.3, routine and operator identity is preserved, and a renamed operator keeps its priority.

Renaming exists for the collision Foundation §1.7 describes: an extended-profile unit cannot apply an indication spelled `DPAR`, `ASYNC`, `AWAIT`, `SNAPSHOT`, `FUT` or `PURE`, since those are reserved in its profile. When an extended-profile unit accesses a module publicising such an indication without renaming it, the access is rejected with `E-LEX-1` and the diagnostic names the renaming form. Collisions are never resolved silently.

Design rationale for the syntax: a bracketed list after the module indicant cannot be confused with a controlled closed clause (`ACCESS A (…)` is a closed clause; `ACCESS A [ … ]` cannot be a slice because a module indicant is not a value), and `AS` as a contextual word reserves nothing (§2).

### 4.5 Profiles

Every unit has a profile (Foundation §0.3), recorded in its interface. Access across profiles:

| Importer | Module | Rule |
|---|---|---|
| extended | extended | ordinary |
| extended | Report | ordinary, subject to §4.4 renaming of colliding spellings |
| Report | Report | ordinary |
| Report | extended | permitted only with a selective import list that names no indication whose mode contains `PURE PROC` or `FUT` and no `PURE OP`; otherwise `E-MOD-5` |

The last rule keeps every qualified mode out of Report-profile text, where the profile's coercion and identification rules know nothing about them.

---

## 5. Interface descriptions

### 5.1 Role

Compiling a prelude packet yields, besides its object code, an **interface description** of the module: everything another compilation needs to check and use the module without its source. Interface descriptions are the contract between separately compiled units; the Foundation's static checks (§2, §5, §6) are performed against them exactly as against declarations in the same packet.

### 5.2 Content

An interface description carries, in a canonical and deterministic text form (`.pa68i`) that is also embedded in the object file in a section named `.pa68_exports`:

| Entry | Content |
|---|---|
| header | facility version, baseline manifest version (Foundation §0.2), profile of the unit, compilation options that affect meaning (Foundation §7.5) |
| modes | the mode graph of every publicised mode indication and of every publicised identifier and operator, hash-consed, with `PURE PROC` and `FUT` as constructor tags (Foundation §2.13.1); equivalence across units is structural (RR 7.3), never by spelling |
| identifiers | spelling, mode, whether a name (variable) or a value |
| operators | symbol, operand modes, result mode, priority for dyadic operators |
| mode indications | spelling and the mode graph node |
| contracts | for every publicised routine value and operation: `none`, `verified pure` (the module's source was checked against Foundation §6.2 and §6.3 by the compiler), or `trusted pure` (declared through a foreign interface or imported with trusted status; companion document F) |
| readiness | the statement that every publicised binding is ready when activation completes (§3.4), and for every publicised `PURE PROC`/`PURE OP` value that it is fully frozen (Foundation §6.2.2); a module cannot publicise an incomplete recursive closure group |
| re-exports | the interface entries of modules accessed with `PUB`, attributed to their origin |
| requirements | the modules accessed, with their interface digests; foreign libraries required (companion document F) |
| digest | a hash of the above; importers record it, so a stale object is detected at link time (`E-MOD-9`) |

### 5.3 Trust

A `trusted pure` contract is a programmer assertion that the compiler cannot verify. The compiler accepts it for eligibility decisions (Foundation §5.12, §6.3) and records in every artifact that the program depends on trusted contracts. A `verified pure` contract is established by the compiler of the module. An importer shall treat the two differently only in reporting; neither waives initialisation or scope requirements (Foundation §6.3).

An attempt to import a routine recorded `none` into a position requiring `PURE PROC` is a mode error (`E-MODE-3`), not a trust error. A mismatch between the trust status recorded in an interface and the status the importer's options allow (for example an option forbidding trusted contracts in a build) is `E-MOD-10`.

---

## 6. Locating modules and composing programs

### 6.1 Base names

The **base name** of a module is its indicant with bold letters as lowercase letters and bold digits as digits; stropping artefacts contribute nothing (`GRAMP GRAMMAR` → `grampgrammar`). Interface descriptions are searched by base name in the search path, trying in order `base.pa68i`, `base.a`, `base.o`, `base.so` (archive, object and shared object files are searched for a `.pa68_exports` section).

### 6.2 Search path and module map

The search path is the current working directory, the directories given by `-I` and `-L` options in command-line order, and the installation's library directories. A **module map** (`--modules-map=basename=INDICANT[,INDICANT]…` or `--modules-map-file=file`) associates indicants with another base name, so that one archive may provide several modules. When no interface is found: `E-MOD-2`.

### 6.3 Programs and libraries

Exactly one packet of a program is a particular-program packet (`E-MOD-11` otherwise). Packets are compiled separately to object files and combined by the system linker; the toolchain emits the module requirements as link inputs. All packets of a program shall be compiled against the same baseline manifest and compatible options (§5.2 header), checked at link time through the digests (`E-MOD-9`).

---

## 7. Interaction with the Foundation

* **Program structure (Foundation §4.9).** Modules are conceptually part of the library prelude (RR 10.1.1.b): their preludes are elaborated inside the user task before or during the particular program, as §3.4 states; a module may not introduce a second user task or a system task.
* **Scope (Foundation §2.10).** Module storage has the scope of the library prelude's environ; a publicised name may be ascribed anywhere in the program. A routine value publicised by a module has the necessary environ of its routine text as RR 5.4.1.2 defines.
* **Memory model (Foundation §4.4).** Publicised variables are potentially shared locations as soon as the program contains a parallel clause; activation and revocation are ordered by happens-before with the first access clause and program completion respectively.
* **Determinism (Foundation §5).** A publicised shareable value may be captured by deterministic bodies (C1). A publicised variable is captured by value (C2). Access clauses inside deterministic bodies are permitted only for modules already activated; an access clause whose module would be activated by the body is rejected (`E-EFF-9`), since activation is a shared effect.
* **Transput (Foundation §3.8).** Module preludes and postludes may perform transput; the standard files are open during both.

---

## 8. Diagnostics

| Code | Meaning |
|---|---|
| `E-MOD-1` | a module facility word used as an indicant while the facility is enabled |
| `E-MOD-2` | no interface description found for an accessed module |
| `E-MOD-3` | conflicting publicised indications within one access list |
| `E-MOD-4` | selective import or renaming of an indication the module does not publicise |
| `E-MOD-5` | profile mismatch: Report-profile unit accessing qualified publicised indications |
| `E-MOD-6` | label, completer, jump out of a prelude, or declaration/access clause in a postlude |
| `E-MOD-7` | `PUB` on a declaration not in the module's own prelude range |
| `E-MOD-8` | cyclic access graph |
| `E-MOD-9` | interface digest mismatch between compilation and link |
| `E-MOD-10` | trust status not permitted by the importer's options |
| `E-MOD-11` | a program with no, or more than one, particular-program packet |
| `E-LEX-1` | (Foundation §1.7) import of an indication spelled like a reserved extension word, without renaming |
| `E-EFF-9` | access clause that would activate a module inside a deterministic body |

---

## 9. Bootstrap subset

The stage-0 compiler is compiled by GNU Algol 68 (`doc/bootstrap.md`). The following part of this facility is what ga68 implements today and is therefore all that bootstrap sources use:

* `MODULE X = [ACCESS A, B] DEF … [POSTLUDE …] FED`, `PUB` on declarations, `ACCESS A, B` before an enclosed clause, `ACCESS PUB B` for re-export; the prelude ends with a unit (write `SKIP` after a declaration-only prelude);
* ga68 reserves the module words whenever its `gnu68` dialect is selected (its default), which the bootstrap build uses;
* exports live in an object-file section named `.a68_exports`; an accessed module is found by its lowercase base name as `base.m68`, `base.so`, `base.a` or `base.o` in the current directory and the `-I`/`-L` directories, in that order; ga68 offers `-fmodules-map` and `-fmodules-map-file`;
* **not available** in ga68 and therefore not used in bootstrap sources: import lists, renaming, profiles, trust and readiness entries, `.pa68i` files, the digests of §5.2, and the postlude ordering guarantees of §3.4 beyond "once per program".

Bootstrap sources that need an indication from another module's interface mode (for example a `DIAGNOSTIC` from module `LEXER` used by module `NEUTRALIZE`'s interface) access that module explicitly: ga68 does not re-export the modes an interface mentions.

---

## 10. Implementation status (stage 1, 2026-11-06; locating modules 2026-11-11)

Stage 1 compiles **programs as wholes**: every accessed module is given to the compiler as a
prelude packet in dependency order (the standard prelude first), lexed with one symbol table,
skeletoned and parsed in parallel (`DPAR FOR`) and linked into one program before analysis, so
that one analysis sees every declaration (`src/syntax/compilation.a68`). Of this document the
following is implemented: §2 syntax of module definitions and access clauses as the bootstrap
subset of §9 defines it (`MODULE … = ACCESS … DEF … FED`, `PUB`, `ACCESS` prefixes), §3.1–3.2
preludes (a prelude is a module routine whose frame stays as the program's globals, activated
once in the given order before the particular program), §4.1–4.2 identification of publicised
indications (the DEF range of every prelude encloses the units after it), §7 program structure
(module routines run in the user task before the particular program). Not implemented yet:
postludes and revocation (§3.3–3.4 items 5–8), re-export marking (`ACCESS PUB`: every accessed
module's publicised indications are visible to all later units), selective import and renaming
(§4.3–4.4), profiles across modules (§4.5), interface descriptions and digests (§5), the module
map (§6.2), and the diagnostics `E-MOD-3` to `E-MOD-7` and `E-MOD-9` to `E-MOD-11`. Separate
compilation through `.pa68i` files is the next module work package.

**Locating modules (2026-11-11).** Since programs are compiled as wholes, what §6 says of interface
descriptions holds of sources for now: a module that a unit accesses and that no packet given
defines is searched by its base name (§6.1) as `base.a68` or `base.a68.md`, and the file is taken
when it defines the module (a file of that name which holds something else is passed over). The
search path is that of §6.2 with two additions that a compilation from sources needs: the working
directory, *the directory of the particular program*, the `-I` and `-L` directories in command-line
order, *the directories of the environment variable `PA68_LIB`*, and the installation's library
(the directory `lib` beside the directory of each prelude packet). A module found is PA/68 text; it
is placed, and so activated, before the first packet that accesses it and after the modules it
accesses itself. `E-MOD-2` reports a module for which no such file is found, with the directories
searched; `E-MOD-8` an access that closes a cycle among the modules found (packets given by name
keep their order and are not checked for cycles).

**Modules and the deterministic extensions (2026-11-11).** A module's declarations are no standard
facilities. Inside a pure routine text or a deterministic body, a publicised variable, routine or
operator of a module comes under the rules of the Foundation Specification §5.3 and §6.2 exactly as a
declaration of the particular program does, and so does everything a module's own routine texts
apply. Only the packets that define the standard environment (the modules `STANDARD`, `GA68` and
`JIT`) are exempt, their facilities being bound statically (§5.12). The implementation took every
packet before the particular program for the standard environment until this date.
