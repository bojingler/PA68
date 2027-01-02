# Foreign Interface and System Integration — Parallel ALGOL-68 (“PA/68”)

## Companion document F — candidate chapter for Foundation Release 1.4

**Status:** Revision candidate. Every rule has been held against the engines, sentence by sentence; from here on a rule
changes only in the ways that [§1.5](#15-what-is-promised-and-what-may-change) names.

It specifies how PA/68 programs call, and are called by, code outside the language, and how the runtime reaches the
operating system.

Its first clients are the standard prelude and the part of the runtime that is written in PA/68, the runtime core
(`rt/core`).

### Reading conventions

As in companion document M. `E-FFI-n` are normative diagnostic codes.

The **manifest** is the baseline manifest of Foundation §0.2. Its numeric ladder and its character decision
(`spec/manifest.md` §2) are:

| Mode | Size |
|---|---|
| `INT`, `LONG INT` | 64 bits, 128 |
| `SHORT INT`, `SHORT SHORT INT`, `SHORT SHORT SHORT INT` | 32, 16, 8 |
| `BITS` | likewise |
| `REAL`, `SHORT REAL`, `LONG REAL` | binary64, binary32, the x87 extended format |
| `CHAR` | a Unicode scalar value |

Section 12 says how the engines do what this document asks. §1.5 says which of its statements bind.

### Contents

| Section | Subject | Parts |
|---|---|---|
| [1](#1-principles) | four principles, and what of this document is a promise | [1.1](#11-foreign-code-is-outside-the-language), [1.2](#12-nothing-crosses-the-boundary-implicitly), [1.3](#13-conservative-by-default), [1.4](#14-bootstrap-neutrality), [1.5](#15-what-is-promised-and-what-may-change) |
| [2](#2-formal-holes) | the syntax of a hole, C objects, holes that are routines | [2.1](#21-syntax), [2.2](#22-routine-holes) |
| [3](#3-mode-mapping) | which mode is which C type, in which direction, platform modes | [3.1](#31-mappable-modes), [3.2](#32-direction), [3.3](#33-platform-modes) |
| [4](#4-ownership-lifetime-and-re-entrancy) | storage lent to C, handles, callbacks, threads of foreign code | [4.1](#41-borrowing), [4.2](#42-memory-the-foreign-side-owns), [4.3](#43-the-foreign-mode), [4.4](#44-callbacks), [4.5](#45-re-entrancy) |
| [5](#5-effects-eligibility-and-scheduling) | effects, `PURE`, `BLOCKING`, cancellation, failures, outcomes held in a callback | [5.1](#51-default-effect-class), [5.2](#52-trusted-pure-holes), [5.3](#53-blocking-calls), [5.4](#54-cancellation), [5.5](#55-failures-inside-foreign-code), [5.6](#56-outcomes-held-until-the-foreign-call-returns) |
| [6](#6-runtime-intrinsics-nest-pa68-) | the runtime's intrinsics | [6.1](#61-the-catalogue), [6.2](#62-the-two-that-a-program-may-name), [6.3](#63-who-reaches-the-others) |
| [7](#7-linking-and-libraries) | libraries, what is linked, what is refused | [7.1](#71-the-link-pragmat), [7.2](#72-where-the-libraries-lie), [7.3](#73-the-systems-linker-decides), [7.4](#74-which-libraries-are-part-of-the-program), [7.5](#75-unresolved-symbols), [7.6](#76-archives), [7.7](#77-names-that-are-pa68s), [7.8](#78-an-object-given-to-the-link) |
| [8](#8-determinism-hazards) | elementary functions of the C library | [8.1](#81-no-builtin-folding), [8.2](#82-pa68s-own-elementary-functions) |
| [9](#9-worked-examples) | four examples | [9.1](#91-a-system-call-through-the-c-library), [9.2](#92-a-function-meant-to-write-into-a-text), [9.3](#93-a-callback), [9.4](#94-an-intrinsic) |
| [10](#10-diagnostics) | the diagnostic codes, and the tests of the callbacks | [10.1](#101-the-codes), [10.2](#102-the-tests-of-the-callbacks) |
| [11](#11-bootstrap-subset) | what GNU Algol 68 implements | [11.1](#111-what-gnu-algol-68-implements), [11.2](#112-what-stage-0-sources-do) |
| [12](#12-implementation-status) | what PA/68 provides, and how | [12.1](#121-intrinsics), [12.2](#122-calls-of-c-functions), [12.3](#123-the-bytes-that-are-no-value), [12.4](#124-the-mark-pure), [12.5](#125-the-mark-blocking), [12.6](#126-a-constituent-inside-a-call-marked-blocking), [12.7](#127-the-wait-for-the-standard-input), [12.8](#128-output-and-c-functions), [12.9](#129-libraries-the-link-of-a-compiled-program), [12.10](#1210-libraries-an-engine-that-loads), [12.11](#1211-libraries-data-and-the-allocator), [12.12](#1212-libraries-what-stays-different-under-an-engine-that-loads), [12.13](#1213-libraries-what-they-see-of-pa68), [12.14](#1214-libraries-the-interactive-engine-and-its-sessions), [12.15](#1215-libraries-their-own-dependencies), [12.16](#1216-libraries-the-names-of-the-runtime), [12.17](#1217-libraries-the-lines-of-a-refused-link), [12.18](#1218-the-compiler-as-a-client), [12.19](#1219-texts), [12.20](#1220-c-objects), [12.21](#1221-routines-as-parameters), [12.22](#1222-not-provided), [12.23](#1223-a-trap-in-a-c-function), [12.24](#1224-errno-behind-a-call) |

---

## 1. Principles

### 1.1 Foreign code is outside the language

The memory model (Foundation §4.4), the determinism theorem (Foundation §5.13), scope rules (Foundation §2.10) and
failure outcomes (Foundation §5.11) describe PA/68 code only.

A foreign call is an action whose effects the language cannot see. Everything it may do must be **declared** at the
interface. The declaration is checked where it can be and recorded where it cannot.

### 1.2 Nothing crosses the boundary implicitly

No PA/68 value acquires a foreign representation, and no foreign value becomes a PA/68 value, except through the mode
mapping of §3 at a declared hole.

### 1.3 Conservative by default

An undeclared effect is the unsafe one: a foreign call is a shared, blocking, possibly failing effect unless its
declaration says otherwise (§5).

The scheduler alone assumes the opposite. A call without the mark `BLOCKING` is taken to return promptly (§5.3), which
can cost progress and never memory safety.

### 1.4 Bootstrap neutrality

The surface syntax is that of the formal hole of the Lindsey–Boom modules proposal as GNU Algol 68 implements it. So
stage-0 sources use the final syntax (§11).

### 1.5 What is promised, and what may change

#### The promise

A program that is accepted keeps its meaning. What sections 2 to 8 say of it is a promise, on every engine: what a C
function is given, what comes back, when it takes effect, and which failure is told.

#### Which engines

Every engine is, in this document, a compiled program (native or through C), the compiled session, the reference
interpreter and its session, with the optimiser and without.

The engine of the web page is none of them. It refuses every call of a C function and every object of C's, with
`F-implementation` (`doc/web.md`).

#### What binds of section 12

Section 12 describes the engines of today. Of it these places bind as sections 2 to 8 do:

| Place | What binds |
|---|---|
| §12.2, "Parameters" | what C receives of each mode, nil names included |
| §12.2, "What the program has not written", "A row given by value", "What a function leaves in lent storage" and "Real results" | what C sees, and what the program sees afterwards |
| §12.2, "One cell, one place" and "Calls that are out at once" | that things lent in one call are one storage where one lies in the other, and what a later call is given where it lies in what an earlier one was lent |
| §12.6 | what goes on beside a call marked `BLOCKING`, and what waits for it |
| §12.8 | the order of a program's output and a C function's |
| §12.19, §12.24 | the texts and `errno` of the library module `CTEXTS` |
| §12.20, the table of what is written | what an object hole yields |
| §12.23 | which call is named at a trap |

#### Names that are taken

The names of C that begin with `pa68` or `pa_` are the implementation's: those its runtime exports, and those the
compilers give a program's routines and tables.

Both lists may grow, `E-FFI-17` with them. So a library's own function of such a name is called today, and no release
promises it.

The other forms of `E-FFI-17` (`r1`, `g1`, `str1` and their like, §7.7) may grow by a form of the same kind, a few
letters with a number.

#### A refusal may be lifted

What is refused today may be accepted later, since a refused program has no meaning to keep. That holds for

- the programs refused at compile time (`E-FFI-n`) and by the link (§7), a thread-local object and the archives of §7.6
  among them;
- the failures of class `implementation` that stand for a limit of one engine: a call's number of arguments (§12.2), two
  modes for one object (§12.20), and what the reference engine cannot do in a callback (§12.21).

A code keeps its meaning: none is given to another mistake.

#### What has no meaning

- What is undefined here: a mismatch of modes (§2.1), storage kept beyond its call or given back within it (§4.1), what
  lies behind an element whose row's elements lie apart (§3.1).
- A truth value whose byte is neither 0 nor 1, read through a name: in a constant of C's, and until the call that wrote
  it has returned (§2.1, §3.2).
- An object that a thread of C's changes while the program reads it (§2.1).
- What an engine that loads libraries cannot do as a linked program does (§12.12).
- The bytes that are no value under a name by which C gives back what the program lent it (§3.1).

#### What has no meaning where storage is shared

- Two things lent to one call, or to two calls that are out at once, that share storage where neither lies inside the
  other: two rows, a structure and the row of one of its fields (§12.2).
- A thing lent to a call while an earlier one is out that was lent a part of it (§12.2).

#### What is described and not promised

- The implementation's own storage and numbers: stubs, records, rings, the turns between two looks, the names of
  routines, files and instructions.
- The address of lent storage, the stride a function is given (§12.2), and the thread that calls it (§12.6).
- The pointer given with a row value without elements, null or not, and the bits of a register beside a result that a
  callback yields (§4.4).
- The order in which constituents, tasks and threads take turns.
- The words of a message. The code, the class of the failure and the position are what it tells.
- What a call costs. Where the text names a cost, it does so for a program that wants to avoid it.

---

## 2. Formal holes

### 2.1 Syntax

```text
formal-hole        ::= NEST [ hole-mark ] language-indicant "row-of-character denotation" [ pending-part ]
hole-mark          ::= PURE | BLOCKING                          -- §5.2, §5.3
language-indicant  ::= C | PA68                                  -- contextual bold words
pending-part       ::= PENDING unit | PENDING ( unit { , unit } ) -- §4.4; PENDING is contextual
```

#### The places of a hole

A formal hole is a **unit** and may occur in a **strong position only**. Its mode is the mode required by that position.

Elsewhere it is refused with `E-FFI-1`. Where the clause around it had to find a mode, the code is that of the clause:
`E-MODE-112` for a primary in parentheses, `E-MODE-113` for an enquiry.

#### The words

| Word | What it is |
|---|---|
| `C`, `PA68` | contextual bold words (companion document M §2): language indicants only directly after `NEST` or a hole mark, ordinary indicants elsewhere |
| `BLOCKING` | likewise contextual |
| `PURE` | the reserved extension word |
| `PENDING` | likewise contextual: it begins a pending part only directly behind the denotation of a hole (a hole is no operand, so nothing else can stand there), and is an ordinary indicant elsewhere |

Formal holes belong to the extended profile. In the Report's own language (`--report`) `NEST` and every word above are
the program's to declare, and there is no hole.

#### The denotation

The denotation names the foreign entity.

| Language | Denotation | Meaning |
|---|---|---|
| `C` | `"symbol"`, an object | the C object `symbol`, accessed as a **value**: its current value is yielded at each elaboration |
| `C` | `"symbol"`, a function | the C function `symbol`: a routine value that calls it |
| `C` | `"&symbol"` | the C object `symbol` accessed as a **name** (the required mode shall be `REF M` with `M` mappable) |
| `PA68` | `"intrinsic name"` | a runtime intrinsic of §6 |

The denotation of a `C` hole is a C identifier (letters, digits and underscores, no digit first), with `&` before it for
a name. Anything else is rejected (`E-FFI-9`): the text goes to the linker as it stands.

#### Whether the mode fits

The programmer is responsible for the correspondence between the required mode and the foreign entity's type. The
compiler checks only that the required mode is mappable (§3).

A mismatch is undefined behaviour outside the language, and the manifest records that such programs have no
compatibility guarantee (manifest §7).

```algol68 program holes.a68
BEGIN
  PROC (INT) INT c_labs = NEST C "labs";       # the required mode is the hole's mode #
  REF INT32 c_optind = NEST C "&optind";       # a name onto a C object #
  INT32 first_optind = NEST C "optind";        # the value of a C object #
  c_optind := SHORTEN c_labs (-7);
  print ((whole (first_optind, 0), " ", whole (c_optind, 0), newline))
END
```

```output
1 7
```

#### When a hole is elaborated

A hole in an identity declaration is elaborated **once**, when the declaration is: `first_optind` above is the value of
the C object at that moment.

A hole in a routine text is elaborated at every call of the routine.

#### What a C object is

An object is one the linker knows by its symbol. Two things are none:

- an object that every thread has for itself, such as `errno` (§5.5 says how that one is read);
- a C array: its name would need bounds, which C does not say. A pointer to its first element with a number beside it is
  §3.1's way.

The name of an object has the scope of the program. A C object is no row: there is no subscript of one.

#### Reading an object

The value read through a name is the bytes as they are.

Where the C side keeps a truth value as another byte than 0 or 1, the value of the object taken by a hole without `&` is
`TRUE` and one thing, as the result of a function is.

What a name yields there is not defined. Behind a call that was given the name it is `TRUE`, if the object can be
written (§3.2).

#### An object that C changes meanwhile

A thread of C's may change an object while the program reads it. That is a race, as it is in C, and what is read
meanwhile has no meaning.

Behind the next call of a C function the program sees the object as it is then, on every engine.

A program that waits for such a change therefore does not read the object in a loop. It calls a C function that waits,
marked `BLOCKING` (§5.3), or gives C a callback (§4.5).

#### An assignation to an object

An assignation to an object stores the value. Its destination is *written as the object* when it is

- the identifier of the object's name: an identity declaration of the hole, `REF S obj = NEST C "&symbol"`, the hole
  also in a closed clause or a cast, the declaration also that of a module;
- a selection from it: `f OF obj`, `g OF f OF obj`.

#### What it leaves in the bytes that are no value

An assignation so written leaves zeros in the bytes of the object's C representation that are no value, the whole
object's, on every engine. A C function that compares or sums the bytes of its object sees zeros there.

Those bytes are the padding of its structures and the six bytes of a `long double` behind its ten (§3.1).

#### A name of an object that travels

Whether the bytes of an object that are no value are zeros is decided by how the destination is written. An assignation
to any other destination is an ordinary store:

- another identity of the name;
- a parameter;
- a variable of names;
- the identifier in parentheses, in a cast or in a choice clause.

An assigning operator, `+:=`, is no assignation. It writes the value alone.

The bytes hold afterwards what the value's storage had, or what they held, and nothing is promised of them.

Where the promise applies, its price is a call of the runtime behind the assignation. No other store pays.

#### An object that cannot be written

An assignation to an object in storage that cannot be written ends the process by the system's signal: a compiled program
at the assignation, the reference engine at the next call of a C function.

### 2.2 Routine holes

When the required mode is a routine mode `PROC (P1, …, Pn) R` (or `PURE PROC …`, §5.2), the hole yields a routine value.

A call of it passes the actual parameters by the mapping of §3 and yields the mapped result.

Parameter and result modes shall all be mappable (`E-FFI-2`).

A hole of a parameterless routine mode `PROC R` maps a C function of no arguments.

---

## 3. Mode mapping

### 3.1 Mappable modes

#### Scalars

| PA/68 mode | C type (LP64 platform ABI) | Notes |
|---|---|---|
| `VOID` (result only) | `void` | |
| `BOOL` | `bool` | `TRUE`/`FALSE` ↔ nonzero/zero on input, 1/0 on output |
| `CHAR` | `uint32_t` | Unicode scalar value; not a byte |
| `SHORT SHORT SHORT INT` (`INT8`) | `int8_t` | |
| `SHORT SHORT INT` (`INT16`) | `int16_t` | |
| `SHORT INT` (`INT32`) | `int32_t` | |
| `INT` (`INT64`) | `int64_t` | |
| `LONG INT` (`INT128`) | `__int128` | two's complement, platform alignment |
| `SHORT SHORT SHORT BITS` (`BITS8`) | `uint8_t` | |
| `SHORT SHORT BITS` (`BITS16`) | `uint16_t` | |
| `SHORT BITS` (`BITS32`) | `uint32_t` | |
| `BITS` (`BITS64`) | `uint64_t` | |
| `LONG BITS` (`BITS128`) | `unsigned __int128` | |
| `SHORT REAL` (`REAL32`) | `float` | binary32 |
| `REAL` (`REAL64`) | `double` | binary64 |
| `LONG REAL` (`REAL80`) | `long double` | the x87 extended format, the platform's `long double` |

Of a `BOOL` result only the byte of the `bool` counts; likewise a byte the function wrote where a truth value was lent
(§3.2).

#### Structures, names, rows and routines

| PA/68 mode | C type (LP64 platform ABI) | Notes |
|---|---|---|
| `STRUCT (f1, …, fn)` of mappable fields | `struct` with the platform's layout and padding | passed and returned by value as the ABI prescribes; the padding is zeros for the function (below, "The bytes that are no value") |
| `FOREIGN` (§4.3) | `void *` | opaque handle, a structure of one field |
| `REF M`, `M` mappable scalar or structure | `M *` | borrowed for the call (§4.1) |
| `[] M`, `M` mappable scalar, as a **parameter** | three parameters `M *elements, size_t length, ptrdiff_t stride` | stride in elements; the row is borrowed (§4.1) |
| `REF [] M`, `M` mappable scalar, as a parameter | the same triple | the foreign code may write the elements |
| `PROC (P…) R` or `PURE PROC (P…) R`, as a parameter | `R (*)(P…)` | a callback trampoline (§4.4; its modes below) |

`STRING`/`[] CHAR` therefore pass as `uint32_t *, size_t, ptrdiff_t`.

#### The modes of a callback

| Part | Mode |
|---|---|
| each parameter | a mode with a C type, or `REF M` with `M` one (a pointer C gives) |
| the result | `VOID` or a mode with a C type; no row, routine or name (`E-FFI-2`) |

A hole marked `PURE` takes `PURE PROC` parameters only (`E-FFI-14`).

#### Integral arguments

An integral argument narrower than a register is extended to the whole register, or to its whole word on the stack, as
its C type says (sign or zero).

That is more than a C compiler promises, so that a callee which reads more than its parameter's type sees the same from
every engine.

Of a result only the bits of its C type are read.

#### The bytes that are no value

A C representation has bytes in which no value lies:

- the padding between and behind the fields of a structure, a structure that is a field included;
- the six bytes of a `long double` behind the ten of the x87 format.

A C function sees **zeros** there in everything it is given at a call:

- in a structure given by value, in its registers and in its words on the stack;
- in a `long double` given by value;
- in what a name refers to;
- in the elements of a row that is lent;
- in a structure that a callback yields to it (§4.4).

#### Why they are zeros

Zeros there are more than a C compiler promises of a caller, and the same from every engine.

So a function which compares, sums or writes out the bytes of what it is given (`memcmp`, a checksum, `write`) has a
meaning.

#### Where they are cleared

Only a call whose parameters have bytes that are no value pays for the zeros; any other is the call it was.

| What is given | Where the bytes are cleared |
|---|---|
| a value | in the copy that is handed over |
| what is lent, the program's own storage | where it lies, before the call; storage that is clean already is read and not written |

The bytes are part of no value, so nothing in the language reads them.

#### Outside the promise

- the bytes behind the end of a structure whose size is no multiple of eight, or behind a `float`, in its register or its
  word on the stack: they are no part of its representation;
- what a function returns or leaves in lent storage: it is taken as it comes;
- an object of C's, which is not written at a call (§2.1; an assignation to it by its identifier leaves zeros there);
- what a callback reaches through a name that C gave it, or through what is made of such a name (a field, a row).

#### Behind a name that C gave a callback

The bytes behind such a name are as C has them. The storage may be a constant's, so these bytes are not written there.

Where C has given back what the program lent it they are not promised: a function finds zeros under C's name, or what C
left. The program's own name of that storage gives the function zeros as ever.

#### When a structure maps

A structure maps when every field maps, a structure among them. Its C type is the `struct` of the fields' C types in
their order.

One of 2^31 - 16 bytes or more is refused (`E-MODE-148`; the manifest, section 10).

| Mode | C type |
|---|---|
| `COMPL` | the structure of its two parts (RR 10.2.2.f), and so of two doubles; the platform's convention treats it as C's `double complex`, both ways |
| `SHORT COMPL` | likewise `float complex` |
| `LONG COMPL` | `long double complex`, as an argument only |

C returns `long double complex` on the x87 stack, and a structure of two long doubles in memory.

#### A row of structures

A row of structures is no parameter.

C takes an array of structures as a pointer to the first with their number beside it: that is a name of the row's first
element and an integer (for the reference engine see §12).

`COMPL` and `FOREIGN` are structures, so `[] COMPL` and `[] FOREIGN` go to a C function in this way too.

#### The row behind an element

A name written as a subscripted row (`c (row[1], n)`) hands the function the row. The bytes that are no value are zeros
in every element of it, the elements before the one named included.

#### A row whose elements lie apart

C finds the next element behind the one named where the row is one as generated or declared, a line of a matrix, or a
trim of these.

The elements of a column, or of the row of one field, lie apart. There the element named is all that a function may
touch: what lies behind it differs between the engines.

The same holds behind the end of a row. Of a trim, that is the trim's own end.

#### What the pass over the row is

Making the zeros is a pass over the row at every such call. A row that is clean is only read.

It concerns rows of long reals and of structures with padding. A row of truth values, or of structures that hold one,
lent so pays a pass of its own behind the call (§3.2).

#### One element of a long row

A loop that gives each element of a long row to a function so pays a pass over the row for every element.

A name that reaches the call another way is one element. `REF S e = row[i]; c (e)` is the way to give one element of a
long row, and the function then reads no other.

#### Which call lends the row

The compiler decides which call lends the row on the program as it is written, for every element mode. Every engine
lends by that decision, with and without the optimiser (§12).

| Of the call | It lends the row | It hands on one element |
|---|---|---|
| what is called | the identifier that an identity declaration gives the hole itself, also a module's | another name of the routine, a routine variable, a parameter, an operator, the hole in parentheses |
| the actual parameter | a subscripted row, also in parentheses, in a cast or at the end of a clause | an identity, a parameter, a choice clause |

#### Modes that do not map

The reals below binary32 (`SHORT SHORT REAL`, `SHORT SHORT SHORT REAL`: FP8, FP4) have no C type. A `LONG LONG`
mode has the C type of the `LONG` one. Every other mode is **not mappable**.

In particular these do not map and are rejected with `E-FFI-2`:

- `REF FLEX …` (its descriptor may be replaced), `REF REF …`;
- unions, `FORMAT`, `FILE`, `CHANNEL`, `SEMA`, `FUT`;
- `PURE PROC` and `PROC` *values* (as opposed to callback parameters), routines with non-mappable signatures;
- multi-dimensional rows, rows of structures, rows of rows, rows as results.

### 3.2 Direction

#### What a function writes into a value is lost

A row parameter whose mode is no name may be read and is not to be written. Where a C function writes into it all the
same, the write is lost, on every engine.

- The compiled engines hand over a copy of the elements unless the value is *fresh for the call*.
- The reference engine always works on a copy.

A value fresh for the call is made for the argument and held by nothing else. It is the snapshot a dereferencing makes
of what a name refers to, or a row display, either taken by this call alone.

#### What never shows the write

No value and no variable of the program shows behind the call what the function wrote, whatever the value is:

- a denotation (which may lie in storage that cannot be written);
- a trim;
- an identity of a variable's value or of a display;
- a parameter of a routine;
- a variable's value that the optimiser keeps in a slot.

#### How it is decided

One predicate decides, on the code the optimiser has left, and its default is a copy.

A value made once before a loop and given to a call inside it is copied at every turn: no label may stand between the
value and the call.

The same holds for a function marked `BLOCKING` (§5.3). The copy is made before the thread leaves the pool's count for
the call, and given back when it has come back.

#### A function that is meant to write

A function that is meant to write has a name parameter and is given a name of the program's own storage (§9).

The parameter is `REF [] M`, or `REF M` where the function takes a plain pointer: there `row[1]` lends the whole row.

#### Truth values behind a name

After a call, a truth value behind a name is made 1 where the function left a byte other than 0 or 1.

The same is done to every truth value of a row lent whole (a name of its element written as a subscripted row, §3.1), of
every element and every dimension.

That is a pass over the row behind every such call, as for the bytes that are no value before it.

A loop that gives each element of a long row of truth values to such a call pays it for every element.

#### Where such a byte is not written

A byte that is 0 or 1 is not written: the name of a C constant, or a row made of that name, may be given to a function
that reads it.

#### Where another byte is written

Another byte is made 1 wherever it lies, if it can be written: in a variable of the program or in an object of C's,
whichever name of it the function was given.

C gives a `bool` whose byte is neither 0 nor 1 no meaning. So the compiled engines make one 1 in C's own storage too. The
reference engine leaves it there.

In storage that cannot be written, a constant of C's, the byte stays. The function reads it as it is, and what the
name yields is §2.1's.

#### Before the call returns

A byte is looked at when the call has returned. What a callback of that call reads there meanwhile is not defined
(§2.1).

#### Copies and borrowing

Scalars and structures are copied in both directions. A row or name parameter is **borrowed**: the foreign code receives
the address of the element storage or location.

- It may read it, and write it when the parameter mode is a name.
- The PA/68 program observes the writes after the call returns (the call is a sequence point; §5.1).

#### What foreign code creates

No mapping yields a PA/68 row created by foreign code.

A name of foreign memory comes in two ways alone: as the name of an object (§2.1), and as the parameter `REF M` of a
callback, for the length of that callback (§4.4).

All other foreign memory enters the language as a `FOREIGN` handle, or where a C function copies it into storage that
the program lends.

### 3.3 Platform modes

Programs that must compile for more than one mapping use **platform modes** declared in one place, as in the bootstrap
sources. Two mappings are there: the ga68 bootstrap of §11 and PA/68 itself.

An example is `MODE TINT = INT` where the C `int64_t` is wanted, with a per-host definition of `TINT`. The manifest
lists the platform modes.

#### Fixed-width names

The standard prelude, which every unit sees, declares the modes of the numeric ladder (manifest §2) under the names
foreign declarations use, as mode declarations and therefore the same modes.

| Names | Modes |
|---|---|
| `INT8`, `INT16`, `INT32` | `SHORT SHORT SHORT INT`, `SHORT SHORT INT`, `SHORT INT` |
| `INT64`, `INT128` | `INT`, `LONG INT` |
| `BITS8` … `BITS128` | likewise |
| `REAL32`, `REAL64`, `REAL80` | `SHORT REAL`, `REAL`, `LONG REAL` |
| `REAL8`, `REAL4` | `SHORT SHORT REAL`, `SHORT SHORT SHORT REAL` |

On x86-64 Linux a C `int` is `INT32`, a `long` and a `size_t` are `INT64`, a byte is `BITS8`. The names say so where
`SHORT SHORT INT` would not.

---

## 4. Ownership, lifetime and re-entrancy

### 4.1 Borrowing

The storage behind a borrowed parameter is valid from the moment the call begins to the moment it returns. The foreign
code shall not retain its address (`E-FFI-3` cannot be checked; the manifest classifies retention as undefined, manifest
§7).

#### Storage that a function gives back

What lies behind a name shall last until the call has returned, storage of C's too. Behind the call the engine looks at
it (§3.2, §12.2) and may write a truth value there.

So a function that frees what it is given, or takes its memory out of the process, is given a `FOREIGN` (§4.3) and no
name.

#### The collector does not move it

Borrowed storage stays where it is from the beginning of the call to its return. Foundation §8.3 permits a moving
collector; this document requires of one that it pins borrowed storage for the call.

The collector of today moves nothing.

#### No transient name

A borrowed name is not obtained from a transient name (Foundation §2.2).

The name of an element or of a part of a flexible row is used where it stands and not handed on (RR 2.1.3.6.c), so
`c (flexible[1], n)` is refused (`E-MODE-145`).

An element of a flexible row is given to a C function as a value, or from a fixed row that took the elements.

### 4.2 Memory the foreign side owns

Memory allocated by foreign code is never managed by the collector. It is referred to through `FOREIGN` handles and
released by the foreign code.

A PA/68 name of it is there only where C gives one to a callback, and only for that callback (§4.4).

### 4.3 The `FOREIGN` mode

```algol68 fragment
MODE FOREIGN = STRUCT (BITS address);
```

A `FOREIGN` value is an opaque handle: a C pointer or token as a bit pattern.

#### Why it is a structure, and shareable

`FOREIGN` is a structure, not a plain `BITS`. So it is a distinct mode for identification and overloading, and cannot be
confused with, added to or shifted like a bit pattern.

`FOREIGN` is **shareable** (Foundation §5.2) because it contains no name. That is harmless: in the deterministic subset
only a C function marked `PURE` can follow a handle (§5.2), and for the mark the programmer answers.

#### The null handle, and a handle made of an address

`NIL` has no `FOREIGN` form. The null handle, whose address is `16r0`, is provided as `null foreign`. The standard
prelude declares the mode and the handle.

A structure of one field has no display. So a program that must make a handle of an address it holds assigns the field
of a variable (`FOREIGN h; address OF h := bits`).

### 4.4 Callbacks

#### The trampoline

A routine value passed where a routine parameter of a C function is required is exposed to the foreign code as a C
function pointer through a **trampoline** made for that call.

That is a stub of code the runtime holds. It leads to an adapter the compiler writes for the routine's signature, which
calls the routine with its environment.

#### How long it lives

The trampoline is valid for the duration of the call that passed it; it ends when the call returns.

A foreign function that keeps the pointer and calls it later calls an ended trampoline.

The process ends with a diagnostic and status 70, unless the stub has been taken again by then.

The runtime takes a stub again only after many others have ended. The behaviour remains undefined.

#### Durable trampolines

A program that must hand a callback to foreign code for longer (an event loop, a comparison function kept in a table)
creates a durable trampoline with the intrinsic `callback` (§6).

It yields a `FOREIGN` handle, the function pointer. The program ends its lifetime explicitly with `release callback`.

#### How a program declares the two intrinsics

`callback` and `release callback` are the two intrinsics a program may name (§6). The program declares them, one routine
text of an identity declaration for every signature it hands over:

```algol68 fragment
PROC durable = (Handler h) FOREIGN: NEST PA68 "callback"
```

An operation declaration is `E-FFI-15`.

The intrinsics are named by `NEST PA68`, a bold word with digits. A program that declares them is written in PA/68's own
dialect, not under `--gnu`.

#### The life of a durable trampoline

A durable trampoline keeps its routine value and environment alive for the collector.

| When C calls it | What happens |
|---|---|
| the routine's environ has ended | the call fails with `F-scope`, by the rule of event routines |
| the environ ends while the callback is under way (halted at a `DOWN`, say) | where its text would go on, it fails with `F-scope` |
| after `release callback` | the diagnostic of an ended trampoline |
| the call was on its way when the trampoline ended (C had called the pointer on another thread) | it runs the routine it called |

`release callback` fails with `F-implementation` where its handle is no durable trampoline that lives: released already,
made by no `callback`, or the trampoline of a call that C kept.

#### Where the environ ends while the callback is under way

The callback may be halted, wait for its units or be out in a function then. What it has begun stands on the same environ:

- the constituents of a clause in it;
- a routine that it gives to a call, on whichever thread the function calls it.

None of that text begins or goes on any more. The callback, or its constituent, fails with `F-scope` where it would go on.

The routine given to a call yields its pending value, and the text that made the call fails behind the function's return.

A program that ends before that ends as it does: no text has run over the environ.

#### What a function is lent inside such a callback

A function marked `BLOCKING` that a callback of another thread calls may be out when the environ ends, and writes into
what it was lent all the same.

A program that lends such a function a name or a row of that environ waits for the callback before the environ ends.

#### A handle that is released names nothing else

A handle released already names no other trampoline, however many have been made since. So each durable trampoline takes
a little storage for the life of the process (§12.21).

A program that makes durable trampolines without end ends with `F-resource-exhaustion` where the system gives no more
of it.

#### The callers of a durable trampoline

Any C function the handle reached may call a durable trampoline, during any foreign call of the program.

Where a task calls it (a pure C function called in a deterministic body), its routine must be pure. A routine that is
not fails with `F-implementation` at that call: the front end cannot see through `FOREIGN`.

`callback` may have a pending part, which is that of its parameter.

#### A name that C gives a callback

A parameter `REF M` is a pointer that C gives. It is a name of C's storage with the scope of the callback's call, on
every engine. The null pointer is the nil name.

Kept beyond the callback it is `F-scope`, also where it names storage of the program's own that the call was lent. The
program's own name of that storage keeps its own scope.

Two names of one storage are one name: `IS` holds, and what is written through one is read through the other. That
holds for a structure and for a field of one, whichever C gives first.

An object is among them, also where its hole is elaborated for the first time inside the callback.

#### A truth value that C passes

A truth value that C passes is 0 or 1 for the routine (nonzero is `TRUE`), also as a field of a structure passed by
value.

Reading one through a name that is neither 0 nor 1 yields what it yields (§2.1).

#### Which task runs the routine

A routine given to a call is called by that call's own logical task.

A C function that calls it on another thread the runtime knows (a worker), in another constituent or from another task's
call ends the process with a diagnostic and status 70.

So does a call after the call's return. The routine is never run elsewhere.

A call has returned when its function has, also where the task that made the call has not gone on yet, or has been left.

A thread the runtime does not know is served by the main thread (§4.5).

#### Cancellation

A callback runs on the logical task that made the foreign call, inside the foreign call's cancellation-free region
(§5.4). Its polls are no cancellation points, nor are those of the tasks it creates.

- A cancellation from outside stops at the callback's boundary.
- A group the routine began is cancelled by its own outcomes only.

The task is cancelled, where it is, at the call's return.

#### The language of a callback

A callback may use the full language its task may use: the user task and a constituent everything, a task of a
deterministic body a pure routine.

A wait inside it that only the call's return could end waits for ever: for a future whose computation waits for the C
function, or a lock the C function holds.

The deadlock policy of Foundation §4.3 reports only what the runtime sees.

#### Outcomes that would leave through the C frames

A jump, a failure or a stop that would leave the callback waits until the foreign call returns. §5.6 has the rule.

Meanwhile the callback yields its **pending value** to C.

A jump to a label of a clause that another constituent elaborates fails with `F-scope` at the jump. A durable callback can
meet that: its routine may stand in one constituent's clause and be called in another's call.

A compiler may warn about a jump out of a routine that is given to C. It never refuses one.

#### The pending part

The pending value of a routine parameter is given by the hole's **pending part** (§2.1), one unit for each routine
parameter of the C function in their order.

It is a unit of the routine's result mode made of

- denotations;
- the identities and operators of the standard environment;
- closed, serial and choice clauses of such units: `PENDING (1 + 2) * 3`, `PENDING (TRUE | 1 | 2)`.

So it needs no environ. It is elaborated where the call is made.

A pending part is given for a routine that yields a scalar. Zeros are the pending value where none is given: a structure
yields its zeros, `VOID` nothing.

#### What the value says to C

For a comparison function zero means equal. For the many C interfaces that read nonzero as "stop", the binding says so:

```algol68 fragment
PROC (INT, PROC (INT) INT32) INT for_each = NEST C "for_each" PENDING SHORTEN 1;   # a jump out of the routine stops the loop #
```

A C function that calls its callback until the callback says stop, and to which the pending value does not say it, never
returns: the program waits.

#### Where a pending part does not fit

A pending part that does not fit is `E-FFI-16`:

- on a hole that is neither a C function given routines nor the intrinsic `callback`;
- more units than routine parameters;
- a unit that needs an environ;
- for a routine that yields `VOID` or a structure.

### 4.5 Re-entrancy

Foreign code may call PA/68 only through trampolines.

#### Threads the runtime does not know

Foreign code may run on threads the runtime does not know. A trampoline invoked from such a thread runs its routine as a
**fresh logical task on the program's main thread** (Foundation §8.1 lets a logical task be a fiber).

It runs at the main thread's next poll or wait, while the calling thread waits for the result.

So the memory-model obligations of Foundation §4.4.4 hold by construction: the callback's accesses interleave with the
program's at a poll, between inseparable actions.

#### While the main thread runs a body

The polls of a deterministic body are no such polls. While the main thread runs the bodies of a parallel loop or the
units of a `DPAR` itself, it serves nobody before it has come to the end of them.

#### A routine of the standard environment

`print` or `open`, as any routine there, is one inseparable action to such a callback, except where it

- calls a routine of the program's: an event routine, or a routine in a transput list or in a format;
- waits for input.

#### The call meanwhile is marked `BLOCKING`

A foreign call during which other threads call back waits for an external event and is marked `BLOCKING` (§5.3). The
main thread goes on and serves the callbacks meanwhile.

A program that does not mark it waits for ever. It loses progress, never memory safety.

A trampoline invoked on the helper thread that runs a constituent's call marked `BLOCKING` (§5.3) runs in that
constituent. The constituent comes back to the main thread for the callback and goes back to the same helper behind it.

#### A failure, a jump and a deadlock

| In a callback of a thread the runtime does not know | |
|---|---|
| a failure | is a program failure (Foundation §8.8: nothing awaits that task) |
| a jump out of it | is `F-scope` (the routine's environ is another task's) |
| a stop, a jump to `fin` | is the program's: its books and its postludes follow as from any other place |

In a session a stop or a jump to `fin` there ends the input, and the thread gets the pending value.

While a durable trampoline lives, or a call holds one that is released, a program whose tasks are all blocked waits for a
callback without a deadlock report (Foundation §4.3: an external event can unblock it).

A call counts as made when it has reached the runtime. One that a thread is about to make is not seen.

#### A call holds its trampoline

A call from a thread the runtime does not know holds its trampoline while it waits and runs.

However many trampolines end meanwhile, it runs the routine it called. That includes a durable one released meanwhile,
its environ asked as at any call.

A trampoline of a call whose call has returned meanwhile is the diagnostic of an ended trampoline. So it is where a
callback through it was halted meanwhile and would go on.

#### When such a callback runs again

A callback from a thread the runtime does not know that is switched away from, raised behind a `DOWN`, or whose call
marked `BLOCKING` has come home, runs again at the main thread's next poll or wait.

The same holds for a constituent of a parallel clause in the callback.

A constituent of the program's at whose poll it was taken up goes on before any other of them.

What the callback wrote is written out before its thread goes on.

Where the call is left that a trampoline was made for, or an outcome waits for that call's return, its callbacks yield
the pending value (§5.6, §12.6). A durable trampoline is served as before.

#### Many calls at once

However many calls wait, the program has its turn between them. A library whose threads call without a pause does not keep
it from going on.

#### A jump to `fin`

A jump to `fin`, and a stop that revokes, leave the callbacks of such threads that were served before and have not ended,
the one that jumps among them. The program that they are part of is no longer elaborated.

Everything else that was under way is left too: the program, where a callback jumps, and every constituent (§12.6).

They run no PA/68 code any more, and the threads get the pending values. A function that is out goes on and returns. So
a postlude may wait for the threads, and for what such a function does.

##### What is called behind it

The text that a routine stands in decides what a callback does that begins behind the jump:

- a routine in the text of a module that is not revoked yet runs, and one of the standard environment;
- any other yields its pending value.

Nothing else counts: neither who calls it (a thread, a function of a constituent that was left, one that a postlude
calls), nor what the routine needs, nor whether its trampoline is a durable one.

An outcome that waited for the return of a function (§5.6) is given up at the jump to `fin`, and does not count either.

##### Where the environ has ended

The environ that such a routine needs may have ended with the program: a range of a routine of the module's that the
program had called. Then the callback yields the pending value too.

What stands around the module is there still, for the postlude itself may use it. So a routine runs that needs a variable
of the program's around its module, or one of the module that holds its own.

##### A module without a postlude

Nothing of it is revoked:

- a packet's that is elaborated once (the static form, spec/modules.md §10.3) is there until the program's end, and its
  routines run;
- any other, and one that is declared in a range, goes with the clause that invokes it, which is a part of the program:
  its routine runs while a module waits that is not older than what the routine needs.

#### Sessions

An input of a session that fails or stops answers these requests with their pending values, without running them:

- the requests it serves;
- those that come until its calls have returned.

A request that comes between two inputs waits for a later input's polls and waits.

##### A function that returns between two inputs

A compiled session goes on with what can run while it reads and builds the next input. A callback of a thread whose
function returns then goes on there.

What it comes to is what it would be in an input. A failure is told, a stop tells nothing, and a jump to `fin` is the
same as a stop.

Every callback under way is left, and the session goes on with the input that it reads.

##### The end of the session

At the end of the standard input the session's modules are revoked. What a session has declared stays all the same, in
an input as in a module.

So every durable routine runs that a postlude has called, also one of a module that has been revoked already. Where a
postlude jumps to `fin`, the modules behind it are revoked as behind any jump to `fin`.

#### Constituents inside callbacks

An input that fails or stops while constituents of its parallel clauses are inside callbacks (halted at a `DOWN` there,
say) ends them first.

1. Each runs again with its end pending.
2. Its callbacks yield their pending values and its C functions return.
3. Then the failure is told and the session goes on.

No C function is left in the middle in a session either.

---

## 5. Effects, eligibility and scheduling

### 5.1 Default effect class

A foreign call has, by default, the effect classes **shared read/write**, **transput**, **blocking** and **failure**
(Foundation §6.1).

Consequently

- it is not an eligible primitive (Foundation §5.12);
- it may not be called inside a deterministic body or a `PURE` routine text (`E-EFF-4`);
- the optimiser treats it as a full barrier.

A full barrier means that no PA/68 access to a potentially shared location may be moved across it, and every potentially
shared location is considered written by it.

A call is a sequence point for borrowed storage (§3.2).

### 5.2 Trusted pure holes

```algol68 fragment
PURE PROC (REAL) REAL c_sin = NEST PURE C "sin";
```

A hole marked `PURE` in a strong position of a `PURE PROC` mode yields a routine value with a **trusted** purity
contract (Foundation §6.3).

The programmer asserts that the foreign function

- reads only its arguments;
- writes only storage reachable from them;
- has no other effect;
- is deterministic for equal arguments.

#### What is recorded

The compiler cannot verify what `PURE` promises. It records

- the contract as `trusted` in the interface;
- that of a routine whose checked text applies the hole as `verified-over-trusted` (companion document M §5.2, §5.3);
- the function's name in every object and program whose text has the hole.

#### Restrictions

- The mark is required. A plain hole in a `PURE PROC` position is rejected (`E-FFI-4`), so that qualification is never
  accidental.
- A `PURE` hole in a position that is not a `PURE PROC` mode is rejected (`E-FFI-5`).
- `BLOCKING` and `PURE` exclude each other (`E-FFI-6`).

### 5.3 Blocking calls

A hole marked `BLOCKING` declares that the call may wait for an external event (file, device, network, sleep).

#### The scheduler, and a call without the mark

The scheduler shall not let a call marked `BLOCKING` occupy a worker when that could prevent runnable logical tasks from
progressing (Foundation §8.2). It may execute the call on a helper thread and suspend the logical task until it returns.

A blocking call's parameters are borrowed for the whole wait.

A call without the mark is assumed to return promptly. A program that lies loses only progress guarantees, never memory
safety.

### 5.4 Cancellation

A foreign call is a **cancellation-free region**: a logical task inside one is not cancelled (Foundation §8.6) until the
call returns. The cancellation point is the return.

A constituent of a parallel clause that a jump terminates inside a foreign call is terminated when that call returns, a
`BLOCKING` call included (Foundation §4.3). The jump does not interrupt the call.

A program failure and a `stop` wait for no other constituent's call. The process ends, with the functions that are out
in it (§12.6). What a callback itself brings about waits (§5.6).

### 5.5 Failures inside foreign code

Foreign code has no failure outcomes.

A trap in foreign code (invalid access, arithmetic fault) is not a PA/68 failure of class `implementation`.

#### A trap

The runtime's handlers report the position of the call if they can, with the code `E-RT-2`. Then the trap's own signal
ends the process. The status is the system's, as for a C program: none of PA/68's stands for it.

What the program has written comes before the diagnostic. No postlude runs (companion document M §3.4) and no book is
written.

A signal that somebody sent to the process is no trap. A handler that foreign code has set takes the trap instead.

#### Errors by convention

Error reporting by convention (return values, `errno`) is the program's business.

C's `errno` is available through a routine of the library, read on the calling logical task immediately after the call,
before any scheduling point (§12.24).

### 5.6 Outcomes held until the foreign call returns

Three outcomes of a callback have a way out that leads through the frames of the C function:

- a jump to a label outside the callback;
- a failure;
- a stop.

Each of them waits until the foreign call returns.

The function of that call is not left in the middle: it may hold locks, buffers, threads that hold storage it was lent.
For the calls that other constituents are in, §5.4 has the rule.

A jump to `fin` and a stop that revokes or writes the books wait likewise. The postludes and the books run behind the
call's return, never while the C function is in the middle.

#### Meanwhile, and when the call has returned

While an outcome waits, the callback yields its pending value to C (§4.4). So do the callbacks of that call, without
running any PA/68 code. The callbacks of a call are

- every one that the function itself calls, through whatever trampoline;
- every one that another thread asks of a trampoline made for this call.

The jump goes on (where it may wait at the next call out), or the failure or the stop takes its course.

Where several outcomes would wait, the first one does and the others are discarded, as for a parallel clause.

§4.5 says what a failure and a jump are in a callback that a thread unknown to the runtime calls.

#### Whichever thread calls

So any thread that calls a trampoline made for this call gets the pending value.

A callback of the call that is under way for another thread is left: it runs no further, and its thread gets the pending
value.

A durable trampoline that another thread calls is served as before. One that the function itself calls is not.

---

## 6. Runtime intrinsics (`NEST PA68 "…"`)

Intrinsics are the fixed-name, fixed-semantics operations through which the standard prelude and the runtime core, which
are PA/68 text, reach the runtime. They are eligible primitives only where the table of 6.1 says so.

The table has the names that are promised. The texts of the standard environment use others, which are PA/68's own
(§12.1).

A name is written as the table has it, in small letters. The catalogue is versioned with the runtime ABI.

### 6.1 The catalogue

| Intrinsic | Mode | Semantics | Eligible |
|---|---|---|---|
| `stdin`, `stdout`, `stderr` | `INT` | descriptors | — |
| `errno` | `PROC INT` | the last error of the runtime's own calls of the system; C's `errno` is another thing (§5.5) | no |
| `callback` | `PROC (P) FOREIGN` with `P` a routine mode that maps as a callback (§3.1) | makes a durable trampoline (§4.4) | no |
| `release callback` | `PROC (FOREIGN) VOID` | ends one (§4.4) | no |

### 6.2 The two that a program may name

`callback` and `release callback` are each the body of a routine text of the program's, one for every signature:
`PROC durable = (Handler h) FOREIGN: NEST PA68 "callback"`.

They are the two intrinsics a program may name: `E-FFI-8` does not apply to them. Another shape is `E-FFI-15`.

### 6.3 Who reaches the others

No intrinsic is in the Report's standard environment. `stdin`, `stdout`, `stderr` and `errno` are identifiers of the GNU
compatibility prelude (`--gnu`), which the `SYSIO` module uses.

User programs use the standard environment instead, except `callback` and `release callback`. Those a program declares
for every signature it hands to C for longer than a call (§4.4).

---

## 7. Linking and libraries

### 7.1 The link pragmat

A packet declares the foreign libraries it needs with the pragmat `PR link "name" PR`: one library name per pragmat, as
the host linker resolves it.

The requirement is recorded in the packet's interface description (companion document M §5.2) and propagated to every
program accessing the module. So the toolchain links the library without user intervention.

Holes resolve symbols at link time. An unresolved symbol is a link error, not a PA/68 failure.

#### Its form

The name is the one the linker's `-l` takes (`m` for `libm`): letters, digits and the characters `_ . + -`, the last
three not at its beginning (an option of the linker is no library).

The word is `link`, its letters small or capital. A pragmat that begins with the word and names no library in this
form is rejected (`E-FFI-10`).

A hole's symbol and a library's name have fewer than 4096 characters (`E-FFI-9`, `E-FFI-10`).

### 7.2 Where the libraries lie

Where the libraries lie is said on the command line: the directories of `-L`, in their order, before the system's own.

A library that is not found is a link error like an unresolved symbol. The program is not built, and no engine runs
anything of it.

The directories of `-L` are where a library's own dependencies lie too. A library linked without a run path finds its
dependency beside it, on every engine.

### 7.3 The system's linker decides

The system's linker decides for every engine, also for those that load a program's libraries into their own process
(§12):

- which file a library's name names, as the linker's `-l` reads it (a shared object, a script for the linker, an
  archive);
- whether every library and every symbol is there;
- which definition a symbol is bound to: that of the first library named that defines it.

#### The libraries' own calls

The libraries' own calls and objects are bound by the same rule, a library's calls of its own functions included, on
every engine. The order is

1. the preloaded libraries;
2. the program's, in the order named;
3. libm, the compiler's runtime and the C library;
4. the libraries' dependencies.

§12 says where an engine that has loaded the C library before them cannot do as a linked program does.

#### Which library is named first

The libraries stand in the order of the units of the program, and in one unit in the order of its pragmats. Each stands
once, where it is named first.

A module stands before what accesses it, so its libraries come before the program's.

Two modules of which neither accesses the other stand in the order in which `--prelude` gives them. Those that are found
stand in the order in which they are first accessed.

#### Modules compiled for themselves, and `-lNAME`

Whether a module is compiled with the program or for itself makes no difference, and the order in which objects are given
to the link makes none. A link of objects alone has the order the program was compiled with.

A library given to `pa68nc` or `pa68cc` with `-lNAME` stands behind all of these.

### 7.4 Which libraries are part of the program

Every library named is, whether or not the program calls a function of it. Its constructors run before the program, in
the order the system runs a linked program's.

They may be named in any order: a library may need one named before it or after it.

The C library and its companions are found on every engine, as the linker finds them (`pthread`, `dl`, `rt`, `util`,
`m`, `gcc_s`).

### 7.5 Unresolved symbols

An unresolved symbol is a symbol of any hole of the program, also of one in a routine that is never called. The names
PA/68's own runtime exports are the implementation's (§12).

A hole cannot name a thread-local object (`errno`, a library's `__thread` variable): it has no single address. Every
engine refuses such a hole as it refuses an unresolved symbol.

That is a reading of this companion, open to lifting.

### 7.6 Archives

A member of an archive is linked as a linked program links it, its own definitions bound in it. That includes a hidden
function, whatever another library exports under its name.

#### Which archives a program can use

- One whose members are position-independent code of a shared object (`-fPIC`).
- One whose code is compiled as the C compiler compiles by default (`-fPIE`), as long as it reads no data of another
  library (`stderr`, `optind`) and has no thread-local variable of its own.

Other code only an executable can hold; the engines that load a program's libraries cannot. Every engine refuses it with
a line that names the member and says to compile it with `-fPIC`.

### 7.7 Names that are PA/68's

Foreign code against the names PA/68's runtime keeps for itself is not supported.

A library that needs one (a plug-in that calls `pa68_sys_flush_fd`) is refused on every engine with a line that names
the name. The engines cannot meet such a need alike.

A hole cannot name a symbol of the forms the compilers give a program's own routines, frames and tables: `pa_r1`,
`pa_a1_r2`, `r1`, `pa68m_...`. Nor can it name `main`. Both are `E-FFI-17`: the program's own definition would answer.

### 7.8 An object given to the link

An object given to the link of `pa68nc` or `pa68cc` that is no PA/68 object (a C object) is linked with the program.

It counts for what the libraries need, by its symbols: the engines' question makes no relocation of it.

A hole onto a symbol it defines is refused, with a line that names the object: the engines that load a program's
libraries cannot see an object. Put it into a library and name the library in a link pragmat.

---

## 8. Determinism hazards

Foundation §5.12.3 requires that an eligible elementary function yields identical bits in every engine.

A `trusted pure` hole onto the C library's `sin` breaks this promise unless every engine calls the same library code.

### 8.1 No builtin folding

A C backend must therefore compile calls to foreign functions **without builtin folding** (`-fno-builtin` or
per-function equivalent).

The reason: gcc folds `sin (1.0)` at compile time with correctly rounded arithmetic, while the library's runtime `sin`
is not correctly rounded.

### 8.2 PA/68's own elementary functions

The elementary functions of the standard environment are PA/68's own and not the C library's. `doc/floating.md` documents
their results: which are correctly rounded, and which are not.

The reference interpreter of the first stage alone takes the C library's, but `sqrt` (manifest §12).

---

## 9. Worked examples

### 9.1 A system call through the C library

The buffer is passed as a name onto its first element. `write` expects a plain pointer, not the (pointer, length,
stride) triple a row parameter would produce.

```algol68 program hello.a68
ACCESS ENCODINGS
BEGIN
  PROC (INT32, REF BITS8, INT) INT c_write = NEST BLOCKING C "write";
  [] BITS8 bytes = utf8_of ("hello" + REPR 10);
  REF [] BITS8 buffer = HEAP [1 : UPB bytes] BITS8 := bytes;
  INT written = c_write (SHORTEN 1, buffer[1], UPB bytes);
  print ((whole (written, 0), newline))
END
```

```output
hello
6
```

The foreign code reads past the first element: that is the programmer's responsibility.

### 9.2 A function meant to write into a text

The function is declared with a name parameter and given storage of the program's own. What it wrote is the variable's.

`wmemset` of the C library takes a plain pointer to its characters (`wchar_t`, a `uint32_t` on Linux) and their number:

```algol68 program filled.a68
BEGIN
  PROC (REF CHAR, CHAR, INT) FOREIGN c_wmemset = NEST C "wmemset";   # wchar_t *wmemset (wchar_t *, wchar_t, size_t) #
  [1 : 5] CHAR buffer := "abcde";
  c_wmemset (buffer[2], "-", 3);
  print ((buffer, newline))
END
```

```output
a---e
```

#### A function that takes the triple

A function written for PA/68, `void fill (uint32_t *e, size_t n, ptrdiff_t stride)`, is given the row's name itself:

```algol68 fragment
PROC (REF [] CHAR) VOID c_fill = NEST C "fill";
[1 : 16] CHAR buffer;
c_fill (buffer)
```

Declared with a value parameter, `PROC ([] CHAR) VOID`, it would lose its writes (§3.2).

### 9.3 A callback

The example wraps `qsort`. The comparison routine is a trampoline for the call.

```algol68 program sorted.a68
BEGIN
  MODE Comparison = PROC (REF INT, REF INT) INT32;
  PROC (REF INT, INT, INT, Comparison) VOID c_qsort = NEST C "qsort";
  PROC ascending = (REF INT a, REF INT b) INT32: SHORTEN SIGN (a - b);
  [1 : 5] INT data := (5, 3, 1, 4, 2);
  c_qsort (data[1], UPB data, 8, ascending);
  FOR i TO UPB data DO print (whole (data[i], 0)) OD;
  print (newline)
END
```

```output
12345
```

### 9.4 An intrinsic

`callback` makes of a comparison a function that C can keep. Here it serves one call of `qsort`, and `release callback`
ends it.

```algol68 program falling.a68
BEGIN
  MODE Order = PROC (REF INT, REF INT) INT32;
  PROC durable = (Order o) FOREIGN: NEST PA68 "callback";
  PROC let_go = (FOREIGN stub) VOID: NEST PA68 "release callback";
  PROC (REF INT, INT, INT, FOREIGN) VOID c_qsort = NEST C "qsort";
  [1 : 4] INT data := (3, 1, 4, 2);
  FOREIGN falling = durable ((REF INT a, REF INT b) INT32: SHORTEN SIGN (b - a));
  c_qsort (data[1], UPB data, 8, falling);
  FOR i TO UPB data DO print (whole (data[i], 0)) OD;
  print (newline);
  let_go (falling)
END
```

```output
4321
```

---

## 10. Diagnostics

### 10.1 The codes

| Code | Meaning |
|---|---|
| `E-FFI-1` | formal hole in a position that is not strong (§2.1) |
| `E-FFI-2` | required mode, parameter or result mode not mappable; a hole as a statement, which requires no mode |
| `E-FFI-3` | (documented, not checkable) foreign retention of borrowed storage |
| `E-FFI-4` | unmarked hole in a `PURE PROC` position |
| `E-FFI-5` | `PURE` hole in a position that is not a `PURE PROC` mode |
| `E-FFI-6` | `PURE` and `BLOCKING` on the same hole |
| `E-FFI-7` | unknown language indicant |
| `E-FFI-8` | intrinsic used outside the library prelude or the runtime (user packets), `callback` and `release callback` excepted |
| `E-FFI-9` | the denotation of a `C` hole is not a C identifier (with `&` before it for a name), or too long (§7.1) |
| `E-FFI-10` | a `link` pragmat that names no library in the form of §7 |
| `E-FFI-11` | `BLOCKING` where the standard prelude given has not the two routines the call is made between (`pa68_blocking_begin`, `pa68_blocking_end`): the mark cannot be kept, and the call is not made without it |
| `E-FFI-12` | `BLOCKING` on a hole that is no C function required as a routine (an intrinsic, an object) |
| `E-FFI-13` | a vector kernel of the runtime applied in a unit that is no module of the installation's library (below) |
| `E-FFI-14` | a routine parameter of a hole marked `PURE` that is no pure routine (`PURE PROC`): a pure C function calls back on the task that calls it (§4.4) |
| `E-FFI-15` | an intrinsic `callback` or `release callback` of another shape than that of §6 (below) |
| `E-FFI-16` | a pending part that does not fit: its hole is neither a C function given routines nor `callback`, more units than routine parameters, a unit that needs an environ, a routine that yields `VOID` or a structure (§4.4) |
| `E-FFI-17` | the symbol of a hole onto C is `main`, or of a form the compilers give a program's own routines, frames and tables (§7.7; `doc/diagnostics/modules.md` lists the forms) |
| `E-SYN-51` | a hole mark given twice (`NEST BLOCKING BLOCKING C`): a formal hole has one mark (§2.1) |

#### `E-FFI-13`

The vector kernels are `pa68_vec_...`, the intrinsics of the standard prelude whose names begin with `vec`.

A unit is no module of the installation's library when it was read from no file. It is none either when its file lies
outside the directory `lib` beside the directory of a file of the standard environment.

The file and that directory are both taken as the kernel names them, links resolved.

#### `E-FFI-15`

The shape is the body of a routine text of one parameter that an identity declaration declares, not an operation's:

- for `callback`, the parameter is a routine whose signature maps as a callback, and the routine text yields `FOREIGN`;
- for `release callback`, the parameter is `FOREIGN`, and the routine text yields `VOID`.

### 10.2 The tests of the callbacks

Foundation §10.3 lists the tests for `deadlock` with durable callbacks. The lists here are those for the other rules on
callbacks.

#### A routine given to a call

The tests for a routine given to a call shall include

- a routine that the function calls once and one that it calls many times, whose results the function uses;
- parameters and results of every class of the platform's convention.

#### What C and a routine give each other

The tests for it shall include

- a name that C gives, read and written by the routine;
- such a name kept beyond the callback, which fails with `F-scope`, whether it names C's storage or storage the call was
  lent;
- two names of one storage, which are one name;
- the null pointer, which is the nil name, and an object's name, which is one with that C gives;
- a structure that a routine yields, whose padding C reads as zeros;
- a name that C gave, handed on to a C function: bytes behind it that are no value stay;
- a truth value that C passes as another byte than 0 or 1, by itself and as a field of a structure.

#### A trampoline called in the wrong place

The tests for the trampoline of a call shall include

- one that C calls after its call has returned, which ends the process with the diagnostic;
- the same where the task that made the call has not gone on yet, or has been left before it did;
- one that C calls from another constituent, from another task's call or on a worker, which ends the process with the
  same diagnostic.

#### Durable trampolines

The tests for durable trampolines shall include

- one that C calls during a later call;
- one whose routine's environ has ended, which fails with `F-scope` at the call;
- one that C calls after its release, which ends the process with the diagnostic;
- one released while a call of it is on its way, which runs the routine it called;
- a release of a handle released already, of one made by no `callback` and of the trampoline of a call, each
  `F-implementation`;
- one that a task calls: with a pure routine, which runs, and with another, which fails with `F-implementation` at that
  call.

#### What a durable trampoline keeps

The tests for it shall include

- a handle released already whose release, after more than 1024 other trampolines have ended, still names no other;
- a call through such a handle, which ends the process with the diagnostic;
- a routine whose environment only its trampoline holds, called after collections;
- durable trampolines made without end, which end with `F-resource-exhaustion` where the system gives no more storage.

#### A call on its way at the release

The tests for a call that is on its way when its trampoline is released shall include

- a `DOWN` that this call ends, and a row that it writes while the program reads it;
- such a call as the last event that could raise a semaphore, behind which the deadlock is reported.

#### Outcomes held until the foreign call returns

Every test of an outcome that is held has a function that goes on behind the callback and shows that it did, before the
outcome takes effect. The tests for the outcomes held until the foreign call returns shall include

- a jump, a failure and a stop out of a callback of the user task;
- a failure out of a callback of a task of a deterministic body;
- a jump to `fin` and a stop that revokes, whose postludes run behind the call's return.

#### Outcomes of constituents

The tests for the outcomes held until the foreign call returns shall also include

- a jump, a failure and a stop of a constituent of a parallel clause inside the callback;
- a jump and a failure out of a callback of a constituent's own call, which wait for the return of that call;
- a constituent that was halted inside a callback, whose jump behind the return of the call is an ordinary one.

#### What else meets a held outcome

The tests for the outcomes held until the foreign call returns shall also include

- a stop that writes the books, which are written behind the call's return;
- the callbacks that C calls while the outcome waits, which run no PA/68 code;
- a durable trampoline that the function calls meanwhile, which yields its pending value;
- a jump to a label of a clause that another constituent elaborates, which fails with `F-scope`;
- a jump that leads through two foreign calls and waits at each;
- two constituents that would both leave the callback: the outcome is the first one's, and nothing of the other's shows.

#### Calls of other constituents

The tests for an outcome while another constituent is inside a foreign call shall include

- a failure and a stop, which end the program with the function in its call;
- a jump, which is done when the function has returned.

#### The pending value

The tests for the pending value shall include

- zeros where the hole has no pending part, for a routine that yields a scalar and for one that yields a structure;
- the value of a pending part, for one routine parameter and for each of several;
- the value of the pending part of `callback`, while an outcome of a durable trampoline's routine is held;
- a formula, a closed clause and a choice clause as the unit of a pending part;
- every pending part that does not fit, rejected with `E-FFI-16`.

#### Threads of foreign code

The tests for callbacks on threads of foreign code shall include

- a callback that a thread the runtime does not know calls, served at a poll of the program and where the program waits;
- a failure in such a callback, which is a program failure;
- a jump out of such a callback, which fails with `F-scope`;
- such a callback that halts at a `DOWN`, and one whose own call is marked `BLOCKING`, which go on at the next poll or
  wait;
- a trampoline of a call that has returned while the request waited, which ends the process with the diagnostic.

#### A stop and a jump to `fin` on such a thread

The tests for them shall also include

- a stop in such a callback, one that revokes and one that writes the books, and a jump to `fin`: each ends the program;
- callbacks under way when one jumps to `fin`, and what their threads ask for later: each yields its pending value, and a
  postlude waits for the threads.

#### What C calls behind a jump to `fin`

The tests for it shall include

- functions of the program, of a constituent and of a callback that are out at the jump, and that a postlude waits for:
  what they call in the program's text yields its pending value;
- a durable routine of a module that is not revoked yet, which runs, whoever calls it, and which halts, fails or jumps to
  `fin`;
- such a routine, called by a function at which an outcome waited, or that an ordinary jump had left, which runs too, and
  whose jump out of itself fails with `F-scope`;
- a name that C gave a callback that the jump leaves: what was written is there, and nobody writes there later.

#### What such a routine needs

The tests for it shall include

- one that needs a variable of the program around its module, or of the module that holds its own, which runs; one over a
  range of a routine that the program had called, which yields its pending value;
- one over a range that had ended before the jump, which fails with `F-scope`;
- one of a module that has been revoked, and one of the program that needs a variable of the module alone: each yields
  its pending value.

#### Such callbacks beside parallel clauses

The tests for them shall also include

- a constituent that computes until such a callback has come, and a parallel clause in the callback, one constituent of
  which is in a call marked `BLOCKING`;
- a jump that leaves a constituent whose function waits for such a thread, which is done when the function has returned;
- a callback of the call that a jump leaves, halted at a `DOWN`: its thread gets the pending value;
- threads that call without a pause, between which the program has its turn.

#### Such a callback over an environ that has ended

The tests for them shall also include

- one that is halted while a routine returns, a jump is made or a block ends that its environ belongs to, which fails with
  `F-scope` where it would go on;
- one that waits for its units, for a jump of its own or behind a failure when that environ ends;
- a routine that such a one gives to a call, a constituent of a clause in it and a label in its text, when that environ has
  ended: none runs, and the next block's row stays as it is.

#### Threads of calls marked `BLOCKING`, and output

The tests for callbacks on other threads shall also include

- a callback on the helper thread of a constituent's call marked `BLOCKING`, which runs in that constituent;
- a stop in a callback on that thread, behind which nothing of the program runs;
- what a callback has written, which is written out before its thread goes on.

#### Cancellation

The tests for cancellation inside a callback shall include

- a task cancelled while its routine runs inside the function, which comes to the routine's end and is cancelled at the
  call's return;
- the tasks that such a routine creates meanwhile, which come to their ends;
- a group begun inside a callback, one unit of which fails, which its own outcome cancels.

#### Sessions

The tests for callbacks in a session shall include

- an input that fails while threads of foreign code call back, which answers them with the pending value;
- a request that comes between two inputs, which a later input's poll or wait serves;
- an input that stops in a callback, of its own call and of a thread of foreign code: the input ends there, the thread gets
  the pending value, and the next input runs;
- an input that fails while a constituent is halted inside a callback, whose function returns before the failure is
  told;
- a constituent of a clause in a callback that fails or stops, which ends the input, and the session goes on.

#### Callbacks over the end of an input

The tests for them shall include

- a durable callback over a local of one that is halted, called in a later input and gone on with in another;
- a callback whose function returns between two inputs, and that fails, stops, would go on over an environ that
  has ended, or comes to the end of its stack there: the session goes on;
- one that fails there while others are under way, which are left;
- a routine of an input, one of a module that waits and one of a module that has been revoked, called by a postlude at the
  end of the session.

#### Declarations

The tests for the routines and intrinsics that a program declares for callbacks shall include

- `callback` and `release callback` declared for several signatures and used;
- each of the two in another shape, an operation declaration among them, rejected with `E-FFI-15`;
- each of the two under `--gnu`, rejected with `E-SYN-26`;
- each of the two inside a pure routine text, rejected with `E-EFF-4`;
- another intrinsic in a program, rejected with `E-FFI-8`.

#### Routines that C cannot call

The tests for them shall include

- a routine that takes a row and one that yields a name, given to a C function, rejected with `E-FFI-2`;
- a routine that takes a routine, one that yields a routine and one that yields a row, given to a C function, rejected
  with `E-FFI-2`;
- a parameter of a hole marked `PURE` whose mode is `PROC`, not `PURE PROC`, rejected with `E-FFI-14`.

---

## 11. Bootstrap subset

### 11.1 What GNU Algol 68 implements

GNU Algol 68 has the formal holes `NEST C "symbol"` and `NEST C "&symbol"` with its own mapping:

| GNU Algol 68 | C |
|---|---|
| `INT`, `LONG INT`, `LONG LONG INT` | `int` (32 bits), `long`, `long long` |
| `BITS` | `unsigned int` |
| `REAL`, `LONG REAL` | `float`, `double` |
| `CHAR` | a 32-bit integer |
| `BOOL` | `bool` |
| string parameters | `(uint32_t *, size_t, size_t)` |

It maps structures of mappable fields too, and routines of mappable signature.

It has no hole marks, no `PA68` indicant, no `FOREIGN` mode and no `link` pragmat (libraries are given on the command
line).

### 11.2 What stage-0 sources do

So the stage-0 sources (`doc/bootstrap.md`) keep three rules.

- They use `NEST C` holes only inside the `SYSIO` module and the hardware-layer bindings. Those are written once with
  **platform modes** (`TINT`, `TBITS`, `TREAL` …), whose definitions differ between the ga68 variant and the PA/68
  variant of the module.
- They use no hole marks. The ga68 variant of `SYSIO` relies on ga68's POSIX prelude where a C signature would need
  `size_t` or pointers that ga68 cannot express.
- They keep the final syntax everywhere else. So nothing is rewritten when stage 1 compiles the same sources with this
  document's mapping.

---

## 12. Implementation status

### 12.1 Intrinsics

The formal hole `NEST PA68 "name"` is the body of the standard prelude's routines and of the runtime core's system
access.

The front end identifies and types holes by their position (§2.1), and each engine expands them. The catalogue of the
named operations is in `src/ir/ir.a68`.

A hole with no expansion is a failure of class `implementation` when elaborated.

#### The system layer

The system layer is the Rust library `rt/sys` with the C ABI functions `pa68_sys_*`: memory, descriptors, files, process
arguments and environment, clock.

The ALGOL 68 side reaches it through the GNU POSIX names of `ga68compat` (`fopen`, `fgets`, `fputs`, `argv`, …). So the
ga68-built stage 0 and the stage 1 built by PA/68 share one `SYSIO` module.

#### The names that are not promised

Every name of §6.1 is provided. The other named operations are PA/68's own: no release promises them, and a program
cannot name them (`E-FFI-8`).

The scheduler, the fibers and the collector of the runtime are C and Rust (`rt/c`, `rt/sys`).

### 12.2 Calls of C functions

A hole `NEST C "symbol"` whose required mode is a routine's yields a routine that calls the C function (§2.2), on every
engine.

#### Parameters

| Parameter | What C receives |
|---|---|
| a scalar or a structure of §3.1 | the value |
| a name of one, `REF M` | a pointer; the nil name is the null pointer |
| a row of one dimension of scalars, or a name of such a row that is not flexible | the first element, the number of elements, the stride in elements; the row behind a nil name is no elements and a null pointer |
| a routine whose signature maps as a callback (§3.1) | a function pointer (§12.21) |

Storage is borrowed for the call (§4.1). The function may read it, and write what a name refers to and the elements of a
row behind a name.

#### Values, results and the number of parameters

The values and results of holes are

- every scalar of §3.1: `BOOL`, `CHAR`, the integers and words of 8 to 128 bits, `SHORT REAL`, `REAL`, `LONG REAL`;
- every structure of them, a structure inside a structure included, `FOREIGN` (§4.3) and `COMPL` among them;
- as a result, `VOID` too.

The compiled engines take any number.

The reference engine takes six integral and eight real ones in registers, and thirty-two words beyond them. More is a
failure of class `implementation` there.

#### How a structure travels

A structure goes as the platform's convention has it (System V for x86-64).

| | Where |
|---|---|
| an argument of at most sixteen bytes | in the registers of its two eightbytes' classes, when each finds one |
| any other argument | whole in memory, at an alignment of sixteen when a 128-bit integer or a long double is in it |
| a result | in the registers of results by the same classes |
| a result that is one long double and nothing else | on the x87 stack |
| any other result | in memory the caller provides |

#### Long reals at the first stage

The reference engine at its first stage, built by GNU Algol 68, computes `LONG REAL` in binary64 (manifest 12). It hands
a long double over and takes it back rounded to that.

From the second stage on, which is the engine an installation has, every number passes exactly, as in the compiled
engines. "Real results" below has the NaNs.

#### The hole as a routine

A hole is a routine of its own with the primal scope, so its value may go anywhere a routine may.

A call of an identifier declared as a hole (`PROC (INT) INT c_labs = NEST C "labs"`) is the C call itself, in place.

#### How the compiled engines call

The compiled engines call the function by the platform's convention. The C backend does so under a declaration of its
own with an assembler label, so no header and no builtin of the C compiler take part (§8).

The symbol is resolved when the program is linked, or when the interactive engine loads the object of an input.

#### How the reference engine calls

The reference engine finds the function by its name, and a generic caller hands the arguments over (`rt/c/pa68ffi.c`).

Every symbol of the program's holes is resolved before the program runs, by the system's linker as for a compiled
program (§12.9). One that is not found is the link error of §7.

A name the runtime exports is looked up among the symbols of the process when the hole is called (§12.16).

#### Storage under the reference engine

The reference engine keeps a name as a cell and a row as cells, not as memory. It

1. lays the values out in storage lent for the call, as C has them;
2. hands over the addresses;
3. takes back after the call what the function may have written (the call is a sequence point, §3.2).

#### One cell, one place

Within one call of the reference engine a cell has one place:

- a name given twice;
- a name with the row it is an element of;
- a row with a trim of it;
- a structure with a name of one of its fields;
- the structures of a row with the row of one of their fields. Its stride is then the structure's size in elements, as
  in the compiled engines.

What is lent is lent the largest first, a structure before a field as large as itself. A thing whose cells all lie in
storage lent already, at equal distances, is that part of it.

#### Calls that are out at once

The same holds of a call made while others are out: calls marked `BLOCKING`, and the call whose callback makes this one.

A thing that the later call is lent to write, and that lies in storage which an earlier one was lent to write, is that
part of it.

So one function sees what another writes, and a semaphore of a C library may lie in a row of the program: one
constituent waits for it, another posts it.

#### A later call that is lent the larger thing

A later thing may hold what an earlier call was lent. The reference engine gives it storage of its own; the compiled
engines have one storage for both. Such calls have a meaning only there.

Lend the larger thing to the first call too, a row by the name of a subscripted element.

#### Things that share storage otherwise

Two things that share storage without one containing the other get storage each under the reference engine: two rows
that overlap, a structure of a row and the row of one field.

What the function writes into the shared part through one of them is lost or kept by the order of the parameters. Such
a call has a meaning only in the compiled engines.

#### An element, or the row

A C function that takes a pointer to a first element and a count beside it reads and writes past the element it was
given (§9).

For that the reference engine lends the whole row when the actual parameter is written as a subscripted row
(`c_memset (bytes[1], …)`). Likewise for a name of the first of several structures, C's array of structures.

It lends one element when the call or the name is written any other way (the table of §3.1).

#### What the program has not written

On every engine the function sees the zero pattern of the mode (manifest §7): zeros, and a blank for a character. That
holds for a value, a field, an element of a row, and what lies behind a lent name.

What the function writes behind a lent name is the program's after the call.

A routine that nobody assigned has no such pattern: a call that gives it to a C function is `F-undefined-value`.

#### A row given by value

A row given by value is the value. The function sees a copy of the elements, as a routine of the language would. What a
name of the same storage has written during the call does not show in it.

#### The stride

The function is given the stride of the engine's storage:

- the row's own in the compiled engines when the row is behind a name (four for a column of a matrix of four columns);
- one for a copy;
- always one in the reference engine, but for the row of one field of lent structures (above).

A function uses the stride; it cannot expect a value of it.

#### What a function leaves in lent storage

What a function leaves in lent storage enters the language as a value of the mode.

- A byte that is not zero where a truth value was lent is `TRUE`. The compiled engines make it one after the call, in a
  row lent whole every one, also behind a jump out of a callback.
- A code that is no Unicode scalar value, where a character was lent or as a `CHAR` result, has no meaning. The compiled
  engines hold the bits; the reference engine fails the call (class `implementation`).

#### Real results

A real result is taken as it comes, of every format. An infinity or a NaN is not a failure of the call: the next
operation on it is checked as any other.

It goes back to a C function with its bits, on the compiled engines always. On the reference engine two things of a NaN
may differ, never its sign:

- a signalling NaN may come back as the quiet one;
- of the payload of a long double the leading bits stay, as many as a binary64 has.

#### Effects

The effects of §5.1 hold through the mode. The routine of an unmarked hole is an unqualified `PROC`.

| Where | Refused with |
|---|---|
| a call of it inside a deterministic body or a pure routine text | `E-CAP-1`, `E-EFF-4` |
| an unmarked hole required as `PURE PROC` | `E-FFI-4` |
| an unmarked hole onto C that stands inside a deterministic body or a pure routine text | `E-EFF-4`, where it stands |

A routine declared inside such a text may be called there because its own text is checked with it. A hole has no text.

#### Marks, intrinsics and diagnostics

Both marks are provided (§12.4, §12.5); both together are `E-FFI-6`.

An intrinsic (`NEST PA68`) outside the units of the standard environment is `E-FFI-8`. An unknown intrinsic name inside
them has no code: it is a failure when it is reached.

- `E-FFI-1`, `E-FFI-2`, `E-FFI-4`, `E-FFI-5`, `E-FFI-6`, `E-FFI-7` (the language indicant), `E-FFI-8`, `E-FFI-9`,
  `E-FFI-10`, `E-FFI-11`, `E-FFI-12`, `E-FFI-13`, `E-FFI-14`, `E-FFI-15`, `E-FFI-16`, `E-FFI-17`;
- of the syntax `E-SYN-51` (a mark given twice: §2.1 has one).

### 12.3 The bytes that are no value

The compiled engines clear the bytes that are no value (§3.1) at the call, by one rule that says which they are
(`c_value_bytes` in `src/backend/cabi.a68`).

| Given | How |
|---|---|
| a structure in registers | masked as its eightbytes are loaded (a float with padding behind it is loaded as a float) |
| a structure or a long double on the stack | the bytes cleared in the copy |
| what a name refers to, the elements of a row that is lent | written by the runtime before the call, and before the bracket of a call that may wait (§5.3) |

What is lent is looked at first and written only where a byte is not zero.

#### What is the program's own

What is not the program's is not written. The scope of the name tells it.

| The scope of the name | Whose storage it is |
|---|---|
| that of a callback which runs | C's: the name is one that C gave it, or is made of one. What C gave back of the program's own is not told apart |
| any other newer than the primal one | the program's: a variable |
| the primal one | the program's where it lies in a block of the collector's heap, or on the data stack of the modules that are elaborated once (of a session: of its inputs) |

Each callback has a scope of its own, which no variable has (`c_gave` in `rt/c/pa68par.c` asks the callbacks the thread
is inside, those around a parallel clause included). A call without a callback asks nothing.

Nothing else of the primal scope is the program's:

- not an object of a C library (§2.1; it may be a constant);
- not storage that a C function handed out the name of, also where such a name was rowed, trimmed or a field of it
  taken.

None of the questions takes a lock.

#### Truth values behind a call

A truth byte that is neither 0 nor 1 becomes 1 behind the call, whatever the scope of the name (`c_truth_made` in
`rt/c/pa68par.c`).

Whether it can be written the place says for the heap, the stack in use and the program's data. Of any other place the
system is asked, by a call that changes nothing and fails where a store would.

- A system that refuses the question leaves such a byte as it is.
- What a thread of C's writes there meanwhile stays: the byte is exchanged only while it is the one that was seen.

#### Through C

Through C the copy of a value is made and cleared by the runtime (`pa_x_c_value`), not in the C text.

For C the bytes between the fields are no part of a structure's value, nor are the six bytes behind a long double of its
value. A compiler that sees a copy and its clearing may

- hand the argument over by its fields;
- hand it over from the variable the copy was made from;
- copy a long double field with its sixteen bytes behind the clearing.

The system's compiler has been seen to do so, with the optimiser. What a function it cannot see into has written, it
hands over byte for byte.

#### The forms in the C text

A structure of more than sixteen bytes goes as an array of bytes of its size and alignment, a long double as a structure
of itself.

`tests/tools/cpad-check.py` reads the forms; `tests/ffi/padding.a68` and the generated calls are the judges.

#### In the reference engine

The reference engine has the zeros by its construction. Every value is laid out scalar by scalar in storage of the
generic caller that is zeroed when it is taken, a long double as ten bytes into sixteen cleared ones.

#### Which call lends a row

The lowering writes the instruction `lend-row`, with the row's name and the argument, for every element mode
(`lend_row_around`).

It stands before a call of a C hole whose actual parameter is a name that the call itself takes out of a row (§3.1).

It is the one decision of which call lends the whole row, made on the program as it is written.

| Engine | What it does at the mark |
|---|---|
| compiled | passes over every element of that row where the element's mode has such bytes, and writes nothing for the mark otherwise |
| reference | lends the whole row where a mark before the call names the argument, one element otherwise (`op_foreign`) |

#### The optimiser changes nothing there

An identity the optimiser puts in place, `REF S e = row[i]; c (e)`, is one element under `pa68run --opt` too. A call in
a routine that it puts in place lends as the routine's text says.

#### What the verifier holds

The verifier holds the shape the reference engine reads.

- A mark stands before its call. Between them stand only marks and the hole `blocking begin`, which the verifier asks by
  name.
- A mark behind the call stands over the hole `blocking end`.

The instruction itself leaves no value and has no place in a frame.

### 12.4 The mark `PURE`

```algol68 fragment
PURE PROC (REAL) REAL c_floor = NEST PURE C "floor"
```

A hole of the language C that is marked `PURE`, in a position that requires a `PURE PROC` mode, yields a pure routine.

Elsewhere the mark is `E-FFI-5`: where an unqualified routine or an object is required, and on an intrinsic.

#### Where such a routine is called

The compiler checks nothing about a function marked `PURE`; it takes the programmer's word. The routine is called in

- the iterations of a `DPAR FOR`;
- the units of a `DPAR`;
- an `ASYNC` clause;
- pure routine texts.

It is handed on as any pure routine, and the hole itself may stand inside a deterministic body or a pure routine text.

Parameters and result have C types as for every hole; names and rows are lent for the call as ever.

#### The calls

The tasks of a program call the function side by side, on as many threads as there are workers.

A function that keeps something between calls (a buffer of its own, a generator's state, a result left in `errno`) is
not what the mark says. Nothing tells the program.

On every engine the call is the instruction `foreign`, a barrier. The optimiser moves nothing across it and nowhere
makes one call of two with equal arguments.

#### In an interface

The interface of a module compiled by itself has a line for every pure routine that it describes: `trusted` for the hole
itself, `verified-over-trusted` for a routine whose text applies one (§5.2; `doc/foreign.md`).

A program compiled with the units it accesses reads no interface. Its section `.pa68` names the C functions taken for pure
(§5.2).

### 12.5 The mark `BLOCKING`

```algol68 fragment
PROC (INT32, REF [] BITS8) INT c_read = NEST BLOCKING C "read"
```

A hole of the language C that is marked `BLOCKING` and required as a routine says that the function may wait.

| Where | Refused with |
|---|---|
| on an intrinsic or an object | `E-FFI-12` |
| where a pure routine is required | `E-FFI-4` |
| inside a deterministic body or a pure routine text | `E-EFF-4`, as every hole without `PURE` |

#### Who calls it, and rows given by value

So only the user task calls a routine marked `BLOCKING`: on the program's first thread, or, where it is a constituent of
a parallel clause beside others, on a helper thread (§12.6).

A row value that is not fresh for the call (§3.2) is copied before the call's bracket opens and given back behind it.
Inside the bracket only the call stands.

#### The collector meanwhile

For the call the first thread is no active worker of the pool.

- What it holds is published to the collector as at a wait in the pool.
- A collection that another worker starts does not wait for the function to return.
- Coming back, the thread waits out a collection that runs.

What is lent to the function stays where it is (the collector moves nothing) and alive (the frame that holds it is
scanned).

The reference engine has one thread, and a program compiled through C never collects. For them it changes nothing that
the first thread is no active worker.

#### The other workers

The other workers go on with the tasks that are queued, the first thread's too.

With one worker a future that is pending waits for its `AWAIT`, as it does behind any computation of the user task. Time
is lost and no outcome, since a future has no effect that the call could wait for.

#### Behind the return

Between the function's return and the thread's coming back the compiled code stores the result. It makes the truth
values in what was lent 0 or 1.

Those are plain bytes of storage the thread holds, written while a collection may run. Nothing is allocated there and no
reference is written.

### 12.6 A constituent inside a call marked `BLOCKING`

The constituents of a parallel clause take turns in one thread. A constituent that calls a function marked `BLOCKING`
while other constituents exist does not hold them. The call is made on a helper thread, and the others go on.

One of them may write into a pipe what the first one's `read` waits for, or lift the semaphore that only the caller will
raise again.

#### Waiting for a function

Where no constituent can run and a call is out, the program waits for a function to return.

The deadlock of Foundation §4.3 is found when no constituent can run and no call is out.

The constituent goes on in the program's own thread when its function has returned and the clause's order comes to it. A
function without the mark is called in place, always.

#### Jumps

A constituent is not ended while its function has not returned. A jump out of the clause that leaves a constituent
inside such a call is done when the function has returned.

What was lent to the function may be a variable or a row of an activation that the jump leaves. The function writes
there when it returns, and nothing can keep a frame after its routine.

What the function wrote stands, its result is dropped, and the constituent does not go on. A function that never returns
holds the jump for ever.

#### While a jump waits

- The constituents that it does not leave go on. So the text behind the label may come later than what they write.
- Calls of durable trampolines by other threads are served, for the function may wait for such a thread.
- The constituents that it leaves run no PA/68 code any more: every callback of the calls they are in yields its pending
  value, whichever thread asks for it. One that is under way is left with them.

A jump further out may leave the one that waits. The outer jump then waits for the function, and the inner one is given up.

#### Failures and stops

A failure ends the program at once, and so does `stop`: the process goes with the function in it.

A jump to `fin` leaves the constituents, and waits for no function: the postludes begin at once. What the function calls
meanwhile is as §4.5 says. When it has returned, its constituent ends.

In a session the input that follows a failed one is taken when the functions that one left have returned.

#### In the compiled engines

The compiled engines let the helper run the constituent's own stack between the two ends of the call. Nothing there
touches the state of a thread, which `tests/tools/waits-check.py` reads from the text.

#### In the reference engine

The reference engine starts the call on a thread with the call's storage and takes its results when the function has
returned.

While the function is out, the storage lent to it and the C objects are exchanged with C at every call of any C
function. Each scalar is judged against what it held at the last exchange.

- What another constituent assigns to a name that was lent reaches the function there. In a compiled program a name is
  an address, and the function sees the assignment at once.
- What another function writes there is seen at once (§12.2, "Calls that are out at once").
- What the function did not write is not written back.

#### The thread

The helper thread on which a constituent's call is made while others exist has the stack of a constituent (manifest
§10). Its end is `F-resource-exhaustion`.

On the reference engine that stack is 256 MiB, also where the program asks for another size.

Which thread calls a function that carries the mark is not the program's to rely on (the program's own where the call is
made outside every parallel clause).

### 12.7 The wait for the standard input

A compiled program that reads the standard input waits as inside a call that may wait. A collection that another worker
needs does not wait for the input, and the other constituents of a parallel clause go on.

A jump that leaves a constituent which waits for input is done when the input has come or has ended.

On the compiled engines a read of any descriptor that would wait is such a wait, and so is the opening of a named pipe.

In the compiled session a collection does not wait for the next input either (`doc/repl/inside.md`). The interpreting
session has one thread.

#### What is not provided

- A write that waits (into a pipe that is full) is as an unmarked call on every engine: a collection that another worker
  needs waits with it, and so do the other constituents of a parallel clause.
- On the reference engine every read, and every opening that waits, holds the other constituents.
- While a jump waits for the functions it leaves, the constituents that it does not leave do not run.
- A jump waits also where nothing of what it leaves was lent.

### 12.8 Output and C functions

What a program has written through its own transput comes before what a C function writes to the same descriptor itself.
It is there when a C function waits for an answer to it.

The runtime of a compiled program holds back finished lines (output into a file or a pipe is written in blocks,
`doc/transput.md`). They are written out before every call of a C function.

A line that is not finished stays the program's. A function that writes to the standard output while the program's line
is open comes before that line.

### 12.9 Libraries: the link of a compiled program

`PR link "name" PR` (§7) is read in any unit of a program, a module found by its name included.

#### What the compiler writes

The compiler names the libraries in the first lines of its output. Into its text it writes a table that names every C
symbol of the program's holes.

A hole in a routine that nothing calls is in the table too, although the emitters write no body for such a routine.

#### What the drivers do

The drivers `pa68nc` and `pa68cc` link the program with the libraries through the helper `pa68link`
(`tools/pa68link.in`, beside the tools). They give it

- every library as needed, whatever the program's own code needs of it;
- in the order named;
- with their `-L` directories.

#### The engines' question first

Where the program has holes or libraries, that link first asks the question of an engine that loads (§12.10).

The table of the holes' symbols is read from the objects, the runtime's names left out, and linked as the engines'
object is.

What that link refuses, the program is refused. So a symbol that only a program's own link defines is no symbol of the
program on any engine. Such are the linker's `__executable_start` and the C start files' `_start`
(`tests/ffi/libs/program_symbols.a68`).

#### At the run and at a start

The run wrappers `pa68nrun` and `pa68crun` let the program find a shared library of a `-L` directory when it runs. They
write no run path into anything they keep.

A compiled program pays at every start a dynamic relocation for every hole, called or not. Its table stays in the
executable.

### 12.10 Libraries: an engine that loads

The reference engine and the interactive engine ask the same helper before anything that names a library or a hole runs:

- the program;
- an input;
- in a session, before the first prompt: the units of the standard environment, the modules given and those found for
  them.

#### The object of the holes

The helper links a small shared object whose table names the program's C symbols. It takes the same libraries,
directories and order, and leaves no symbol undefined (`-z defs`, and the libraries' own needs).

The object's own table has names with a dot (`pa68.holes.count`), which no C library can define.

#### What follows from the link

- A symbol two libraries define is the first one's.
- A script for the linker and an archive are read as the linker reads them.
- The code called is the code the linker chose.
- A version is the one the linker binds (the default).

#### The root

The engine loads that object as the loader itself loads a program: under a root, a shared object of names alone that
`rt/c/pa68ffi.c` writes (`root_write`). Its dependencies are, in this order,

1. the preloaded objects (`LD_PRELOAD`, `/etc/ld.so.preload`);
2. the holes' object;
3. that object's own dependencies in their order: the libraries in the order named;
4. libm, the compiler's runtime and the C library, whatever the holes need of them, as a linked program's list has them.

The libraries' dependencies follow breadth first (`libm_dependency.a68`).

#### How names are bound

The load binds deeply (`RTLD_DEEPBIND`). Every object of it looks a name up in the root's list before it looks in the
process, where the engine's executable and its C library come first.

So these are bound as in a linked program, whose list is the same behind its own executable:

- the table of the holes;
- the libraries' calls of one another, of the C library and of themselves;
- their objects;
- their constructors.

The tests are `own_calls.a68`, `one_another.a68`, `first_named.a68` and `own_preloaded.a68` of `tests/ffi/libs/`.

### 12.11 Libraries: data and the allocator

#### Data of the process

Data of the process stay the process's. The root defines them, as absolute symbols, before anything else in the list
does.

They are the data of the C library that the engine's executable has a copy of (a copy relocation: `environ`, `stdout`,
`stderr`), under every name the C library has for them.

The C library itself uses the copies. A library bound past them would read `environ` in a place nobody writes
(`environment.a68`).

A name that a library of the program defines itself is left to that library (`own_environ.a68`).

#### The allocator

The allocator is the process's as well. The C library has allocated there before a program's library comes, and what its
`strdup` or `getline` hands out is freed by the libraries.

| A library of the program defines | The root defines as the process's |
|---|---|
| a name of the allocator's family (`malloc`, `free`, `realloc` and the others the C library lets a program replace) | that name |
| `malloc` | also all the library's functions of the C library's names |

The tests are `allocator.a68`, `allocator_parts.a68` and `allocator_self.a68`.

A hole onto such a name is the library's.

What the libraries define is read from their files before the load, because their constructors run in it.

### 12.12 Libraries: what stays different under an engine that loads

#### A library's allocator and its own C functions

A library's allocator serves the holes alone. So its blocks and the C library's can meet and end a program that runs
when it is linked. Preloaded, the library serves the engine too.

A C function such as `write` or `strlen` that a library defines serves the runtime of a linked program too, never the
engine's.

#### Libraries that load others

A library that loads others itself (`dlopen`) has them look in the process first.

`dlsym` with `RTLD_DEFAULT` inside a library bound to itself finds an earlier library's name first, because a deep
binding takes no notice of `DT_SYMBOLIC`.

#### Names of a program's own

A library's own `_start`, `_end`, `_edata`, `__bss_start`, `data_start` or `_IO_stdin_used` is the program's in a linked
program, as in C.

An archive's member that defines a name of the form those routines have (`pa_r17`) is refused by the native link alone.

#### A sanitizer

A sanitizer's runtime ends the process at a deep binding. Where one is there (`__sanitizer_print_stack_trace`),

- the object is loaded without the root;
- the holes are bound by the same list (`as_linked`);
- the libraries' own calls look in the process first (`tests/ffi/libs/no_deep.a68`).

### 12.13 Libraries: what they see of PA/68

The libraries see nothing of PA/68. `tests/tools/exports-check.py` reads the symbol tables for all three of the
following.

An engine that loads libraries exports the names of the runtime alone, to which the objects of the interactive engine
are bound (a dynamic list made from `rt/c/pa68ffinames.h`).

#### A program linked with libraries

A program linked with libraries exports none of its names to them: neither its routines nor `main` nor the runtime's (a
version script and `--exclude-libs` of `pa68link`).

Otherwise a library's own function of such a name would be called in the program's place, or the program's in its place.

#### The runtime's archive

The runtime's archive has none of the functions of libm that the language of the system layer brings
(`rt/sys/own_names.sh`). Otherwise a compiled program's holes onto `floor` or `cbrt` would be bound to those.

### 12.14 Libraries: the interactive engine and its sessions

#### Stubs, and the C objects of holes

The interactive engine's objects call the holes' C functions through stubs of their own that jump to the linked
addresses (`rt/c/pa68jit.c`).

A stub's name has a dot, `pa68.hole.NAME`, and the object's calls are renamed to it. So no stub can meet a library's
definition.

The C objects of holes are reached likewise, by an absolute symbol of the table's address that the object leaves to the
loader (a dynamic list). The linker binding it in the object would add the load's bias.

#### Inputs, and each object's own definitions

Every input of a session that adds a hole or a library makes a new object, linked with the objects made before it.

So an archive's member that an earlier input linked is not linked again: its constructors run once.

The earlier objects are reached through the descriptors kept of them. No program the engine starts is given these but
the helper; they are closed when its other children start.

Every object binds its own definitions in it as an executable binds them (`-Bsymbolic`). That is for a member compiled
as the C compiler compiles by default (`-fPIE`).

### 12.15 Libraries: their own dependencies

Every link finds a library's own dependencies in the `-L` directories (`-rpath-link`). The engines' object has them as
its run path, the run wrappers as `LD_LIBRARY_PATH`.

#### A library with a run path of its own

A library with a run path of its own (`DT_RUNPATH`) takes no other object's run path for its dependencies.

Where the run wrappers' `LD_LIBRARY_PATH` finds such a dependency in an `-L` directory (the first that holds its name),
the engines' object names it itself, behind its own libraries and the C library.

It does so in the loader's breadth-first order, which the loader's list mode on the object alone tells. So the engines
take the copy and keep the order the linked program has.

A dependency found elsewhere is found there by the engines too. One found nowhere is the load's refusal.

### 12.16 Libraries: the names of the runtime

The names PA/68's runtime exports are listed in `rt/c/pa68ffinames.h`. The list is generated from the runtime by
`rt/c/gen_ffinames.py` (`make ffinames`) and held by `make check-generated`. It counts the runtime's weak and common
exports too.

A name is the runtime's because the runtime exports it. A library's function that begins as the runtime's names do goes
to the linker as any other (`tests/ffi/libs/user_prefixed.a68`).

They go to no linker:

- a compiled program is linked with the runtime;
- the reference interpreter has none of its own, and the compiler's texts it runs name some (HOSTTEXT's PA/68 variant,
  the JIT's unit).

#### Where the reference interpreter finds them

The reference interpreter looks the runtime's names up in its own executable when the hole is called, never in a
library.

Where it has none, the call is a failure of class `implementation`, as on the interpreter PA/68 builds, which exports
none.

### 12.17 Libraries: the lines of a refused link

What the linker refuses, `pa68link` tells in one set of lines for every engine, the tool's name before them, with the
status of a refused program (3).

`tests/tools/libs-check.py` holds them.

#### Libraries

```text
the library NAME of a link pragmat is not found (libNAME.so, in the -L directories or those of the system)
the library PATH needs C symbols that no library of the program has (name the library that has them in a link pragmat)
the library PATH needs NAME, a name of PA/68's runtime, which foreign code cannot use
```

The first line is without "of a link pragmat" for a library given with `-lNAME` to `pa68nc` or `pa68cc`.

#### Members of archives

```text
the member MEMBER of the library PATH needs C symbols that no library of the program has (...)
the member MEMBER of the library PATH needs NAME, a name of PA/68's runtime, which foreign code cannot use

the member MEMBER of the library PATH is no position-independent code, which the engines that load a program's libraries cannot load: compile it with -fPIC
```

#### Holes

```text
the C symbol NAME of a formal hole is in no library of the program (the libraries of its link pragmats and those of the engine)
the C symbol NAME of a formal hole is defined by the object PATH given to the link, which the engines that load a program's libraries cannot see (put the object into a library, and name the library in a link pragmat)
the C object NAME of a formal hole is a thread-local object, which a hole cannot name (it has no single address)
```

A symbol that only a library's own dependency defines has the first line. The symbols of that line are told each once,
in the order of their names.

#### Objects given to the link, and what a member needs

```text
the object PATH needs ...
the C symbol NAME is only in a library that a library of the program needs, which the link does not search for the program's own needs (name that library in a link pragmat)
```

The second line is for what a member or an object needs; a hole's symbol of that kind has the hole's line.

#### The surroundings

```text
the C compiler cc is not there: ...
the linker ran out of file descriptors (the limit of open files, ulimit -n, is too low for the link)
no directory can be made for the link ... (REASON)
the list of the runtime's names FILE is not there
the list of the runtime's names FILE is not the one of the runtime beside it
```

- The first is told in an installation without a C compiler. An interpreter needs one for programs with holes or link
  pragmats alone.
- The third is told where `TMPDIR` cannot be written.
- The last two are about `pa68ffinames.txt` beside the runtime, whose first line names the runtime it was made for.

Everything else is told in the linker's own words, which it speaks under `LC_ALL=C`.

#### Nothing is left behind

Where a library is not found or a symbol is missing, nothing is loaded and no constructor runs. So in a session an input
refused so leaves nothing behind.

A later input that calls a function of a library named beside the missing one, without naming it, is refused as one that
names no library.

#### In an interface

The interface of a module compiled by itself names the libraries of its link pragmats, and a program that accesses the
module is linked with them. A unit that is compiled with the program has no interface.

#### When the link is made, and the helper's end

One small object is linked

- for a run that has holes or link pragmats;
- for an input of a session that adds any;
- beside the link of such a compiled program.

The interactive engine besides reads its own object's relocations and renames its calls and C objects for the stubs.

The helper's end is waited for also where the program has set `SIGCHLD` to be ignored.

### 12.18 The compiler as a client

The reference engine reaches its generic caller through `NEST C` holes (`src/sysio/foreigncalls.a68`).

That is one text for GNU Algol 68's mapping at stage 0 and for this document's from stage 1 on, over the platform modes
`TINT` and `TREAL`.

### 12.19 Texts

A C function takes a text as bytes with a zero behind them and gives one back as a pointer into its own memory.

The library module `CTEXTS` (`rt/lib/ctexts.a68`, `doc/libraries.md`) has both ways:

- `c_string (s)[1]` is the pointer for a `REF BITS8` parameter;
- `c_text_at (p)` is the text at a handle.

The conversions between a text and UTF-8, `utf8_of` and `text_of_utf8`, are PA/68 text of the module `ENCODINGS`.

### 12.20 C objects

A hole onto C whose required mode is no routine's is an object (§2.1).

| Written | It is |
|---|---|
| `INT32 n = NEST C "optind"` | its value when the hole is elaborated |
| `REF INT32 p = NEST C "&optind"` | its name, of the primal scope, through which the program reads and writes the object itself |
| `PROC now = INT32: NEST C "optind"` | its value at every call, the hole being the body of a routine text |

What a thread of C's changes meanwhile is §2.1's: the value behind the next call of a C function counts.

The mode is a scalar or a structure of §3.1, `FOREIGN` for a pointer.

An object hole inside a deterministic body or a pure routine text is refused as every hole onto C (`E-EFF-4`).

#### In the compiled engines

The compiled engines address the object as the linker resolves it. The C backend does so through a declaration of its
own with an assembler label; the native backend through the global offset table, in a session too.

#### In the reference engine

The reference engine keeps a cell for an object, one for an address, so two names of one object are one name.

The interpreter itself reads and writes cells, not C's storage. So it exchanges the objects with C at the calls of C
functions:

- before a call, every scalar that the program has changed in an object it has taken is written to it;
- after the call, every one is read back.

What the program has not changed is not written: an object may be a constant of its library, in storage that cannot be
written.

#### Between two calls

An object that a thread of C's changes between two calls has its old value in the cells until the next one. A compiled
program reads the storage itself.

#### The bytes that are no value

The reference engine writes encoded, scalar by scalar, so it does not write the bytes of a structure that are no value.
The compiled engines store the bytes of the value as they are.

Behind an assignation by the object's identifier or a selection from it (§2.1), the lowering writes the instruction
`c-clean` with the object's whole name, where its mode has such bytes.

| Engine | At `c-clean` |
|---|---|
| compiled | they call `pa_x_c_pad_object`, which looks at those bytes and writes zeros where they are not zero |
| reference | it does the same in C's storage itself, byte by byte, never a scalar |

So what a function running beside the program (§5.3) has changed stays.

#### An object given to a C function, and one object with two modes

A name of an object, or of a field of one, given to a C function is the object's own address on every engine.

Two modes for one object are two ways of reading one storage in a compiled program. In the reference engine it is a
failure of class `implementation`.

### 12.21 Routines as parameters

A routine given to a C function is a trampoline for the call on every engine (§4.4).

#### The stub

The stub lies in pages the runtime makes, written while not executable, then executable and never written again
(`rt/c/pa68ffi.c`). Its slot leads to code for the signature:

| Engine | What the slot leads to |
|---|---|
| native | an adapter the compiler writes, in assembly |
| through C | an adapter the compiler writes, a C function reached through a bridge that puts the record into a thread-local |
| reference | one generic entry, which lays the arguments out as C gave them and comes into the interpreter through the entry the interpreter hands with each call it makes |

#### Where the routine runs

The routine runs on the calling task on the calling thread:

- the main thread, for the user task or a constituent. Inside a call marked `BLOCKING` that is made in place, the thread
  rejoins the pool's count for the callback;
- a worker, for a pure routine of a task.

#### Outcomes that wait

Outcomes that wait are held as §5.6 says on every engine, the program's failure and a stop included, also outside a
session.

A fiber's outcome that waits is part of its context: the fibers of the main thread take turns. A fiber's record of its
innermost boundary is right at every moment.

#### In the reference engine

The reference engine runs a callback as a nested run of the calling task.

At a callback's entry and exit it exchanges the storage lent to the calls that are out with C. So the routine reads a
row that qsort sorts as qsort has it.

A callback that a jump to `fin` leaves has no exit. The exchange is made at the jump, before the thread is answered, and
the names that C gave the callback are looked at no more.

#### Durable trampolines

`callback` makes a record that lives until `release callback` ends it. The record has the witness of its routine's
environ as an event routine has it, asked at every call through it, and whether the routine is pure.

`release callback` asks whether the handle is a stub of the runtime's pages (any bits may reach it), and whether its
record is a durable one that lives.

While a durable trampoline lives, a program whose tasks are all halted waits for a callback.

#### Threads the runtime does not know

A callback that a thread unknown to the runtime calls is a request in a queue (`rt/c/pa68ffi.c`), on which that thread
waits.

| Engine | How and when it is run |
|---|---|
| compiled | as a fresh fiber of the main thread, at a poll of the user task or a constituent and where it waits (a `DOWN`, the idle context, a join, an `AWAIT`) |
| reference | as a fresh task, every 4096 steps of the user task or a constituent and where it waits |

The fiber runs the adapter's inner part, with the adapter's frame on the waiting thread's stack.

A call marked `BLOCKING` that the user task makes while a trampoline lives, or once a durable one has been made, goes to a
thread of its own, so that the main thread serves meanwhile.

#### On the thread of a call marked `BLOCKING`

A callback on the thread of a constituent's call marked `BLOCKING` runs in the task that made the call. So does one on
the thread that the user task's call marked `BLOCKING` has while a trampoline lives (above).

An outcome that waits does so in the call's record.

- The compiled engines bring the fiber home from its helper for the callback and give it back to the same helper behind
  it. The function goes on on the thread it began on.
- The reference engine runs it as a nested run of that task.

#### A constituent ended inside a callback

A constituent that a sibling's jump ends while it is inside a callback, or while its call has come home for one that has
not begun, runs again with its end pending:

1. it lands at its callbacks' boundaries;
2. its C functions return;
3. it ends;
4. the jump goes on.

#### Whose call it is

A routine is called by its call's own task alone: a stub knows the task, the fiber and the worker of its call.

Tasks made inside a callback carry a mark that stops a cancellation from outside at the callback. A task inside a
callback of its own call is no stop for its children.

#### Registers, and names that C gives

The compiled adapters give C every callee-saved register back, `r15` too, also behind an outcome that lands.

Where C gives a name into storage the reference engine mirrors, that engine gives the routine the cell it has for it,
a structure's or a scalar's. The cell goes with the callback's scope beside it (`ForeignName`).

An object whose hole is elaborated while a callback has its cell takes that cell.

#### Stubs given out again

The stub of a call's trampoline is given out again after 1024 others have ended. That of a durable one is given to no
later trampoline: sixteen bytes of a page of stubs for each.

A stub that ends keeps naming its record until it is given out again, and a request of another thread holds the record
it names (`holds`).

The records kept after their end go back in the order they ended, a held one behind the others again. The reference
engine's entries follow the foreign layer's ring.

The reference engine has a ring of stubs of its own beside the compiled runtime's; the interpreter PA/68 builds has
both.

#### When a poll looks

Where requests wait, the user task's polls owe a look only while the main thread can serve (`cb_due`, set and cleared
under the pool's lock on both sides).

A poll switches to a served callback or a constituent below one, never to another constituent of the clause it stands in.

A world of one thread collects only where a collection is due.

#### What the reference engine cannot do

The reference engine cannot do the following; each is a failure of class `implementation`:

- inside a constituent, a callback that halts at a `DOWN`, has a parallel clause or starts a call that may wait: the
  engine cannot leave the C function meanwhile;
- a jump to `fin`, or a stop that revokes, from a constituent of a parallel clause inside a callback: it cannot hold it
  there, and the compiled engines hold it;
- a callback of another thread that halts at a `DOWN`.

Nor does it end a constituent halted inside a callback by a sibling's jump, for none can halt there.

#### A parallel clause in a callback of another thread

A parallel clause there is `F-implementation` under the reference engine where none of its constituents can run and no
call of theirs is out. That is told at once, also where another callback might raise the semaphore.

#### Where the reference engine's program stands

While a callback of another thread is in a call marked `BLOCKING`, the program itself does not go on under the reference
engine. A function that waits there for what the program does waits for ever.

#### The reference engine's reads, and a session

The reference engine's reads of the standard input are no waits for callbacks, as they hold the other constituents too
(§12.7). A program whose read waits for a callback of another thread waits for ever there.

The interpreting engine's failure at a `DOWN` inside a callback is told where the compiled session tells the input's own
failure. The two transcripts differ in that line alone (`tests/ffi/sessions/callbacks_left_inside.in`).

#### Threads and the collector

A thread of a C library takes nothing of the program's collector, so its end leaves nothing behind.

Foreign code that calls the collector's own entries on a thread of its own is refused where workers exist
(`F-implementation`, status 70). Such a thread takes part in no collection (`doc/native/collector.md`, "The threads of
the collector").

### 12.22 Not provided

Variadic C functions have no mapping at all: a hole's mode fixes the number of parameters.

### 12.23 A trap in a C function

The signals are `SIGSEGV`, `SIGBUS`, `SIGILL`, `SIGFPE` and `SIGABRT`. The line names the call and the function; for a
hole called through a routine value it names the hole.

```text
prog.a68:12:7: error E-RT-2: a segmentation fault (SIGSEGV) while the C function strcpy ran in task main
```

#### Which call it is

| The trap comes | What is told |
|---|---|
| in the function, however deep in its own calls, on whatever thread the call runs | that call |
| in a function that a callback has called | the call in the callback |
| in the function, behind a callback | the outer call |
| in a thread that a C library began | that it is one, without a place |
| in a library's handler of a signal that interrupts a function | the call of that function |

Every engine keeps the call in progress apart from the stack. So the line holds where the function has written over the
stack, or runs on a stack of its own.

C's `longjmp` over a callback is outside this rule: the line may name the call that has jumped, or none comes.

#### What is no trap of a C function

- a fault of the program's own code or of the runtime, also inside a callback;
- a signal from another process, or one that the program sends itself by `kill`;
- a fault in the child of a `fork`, whose output is its parent's.

Then the signal ends the process as it does without PA/68: no line is written, and the output held back is lost. A trap
whose signal the function itself holds back ends the process so too.

The end of the stack inside a C function is `F-resource-exhaustion`.

#### Handlers and sessions

A library that has set a handler for one of the signals, in a constructor or later, keeps it. It is called as the system
would call it.

Where several calls fail at one moment, one of them is told.

A session ends with the process, on both engines, and a second line says so.

What C itself holds in the buffers of its streams is lost, as in a C program.

### 12.24 `errno` behind a call

The library module `CTEXTS` has the routine:

| Routine | Mode | Yields |
|---|---|---|
| `c_errno` | `PROC INT` | C's `errno` as the logical task's last call of a C function left it |
| `clear_c_errno` | `PROC VOID` | nothing; the next C function finds 0 there |
| `c_error_text` | `PROC (INT) STRING` | the C library's text for a number (`strerror`) |

#### From when to when

The next C function finds the value as it stands, 0 behind `clear_c_errno`. For the program it holds from the return of the
call to the first of

- the next call of a C function by the same logical task;
- an operation of transput;
- a scheduling point: an `AWAIT`, a `DOWN`, a parallel clause, a `DPAR` clause or loop.

#### What does not change it

What the implementation does between them on its own account:

- storage for the program, a collection, a copy of a long row, the work of a device on a row;
- a future that is begun, a durable callback that is made or released;
- the end of a call marked `BLOCKING`, with its way back from another thread;
- a callback served for a thread that is not the program's (§12.21).

#### Where a callback comes between

A routine that a C function calls back finds what the function has left. What the routine's own calls leave, the function
finds, as in C.

#### Who may ask

The user task, with its constituents and callbacks. The routines are not pure, so a deterministic body applies none of them
(Foundation §5.3).

#### Sessions

The value of the last call of an input is there for the next input, also where the input has failed behind the call.
