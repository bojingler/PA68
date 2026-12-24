# Foreign Interface and System Integration — Parallel ALGOL-68 (“PA/68”)

## Companion document F, Draft 1 (2026-11-04) — candidate chapter for Foundation Release 1.4

**Status:** Draft. Specifies how PA/68 programs call, and are called by, code outside the language, and how the runtime reaches the operating system. The user's mission statement gives this facility priority because the runtime written in PA/68 is its first client.

### Reading conventions

As in companion document M. `E-FFI-n` are normative diagnostic codes. The **manifest** is the baseline manifest of Foundation §0.2 with the numeric ladder of decision D29 and the character decision D5 (`INT` 64 bits, `LONG INT` 128, `SHORT INT` 32, `SHORT SHORT INT` 16, `SHORT SHORT SHORT INT` 8, `BITS` likewise, `REAL` binary64, `SHORT REAL` binary32, `LONG REAL` the x87 extended format, `CHAR` a Unicode scalar value; `spec/manifest.md` §2). Section 12 says what of this document is implemented.

---

## 1. Principles

1. **Foreign code is outside the language.** The memory model (Foundation §4.4), the determinism theorem (§5.13), scope rules (§2.10) and failure outcomes (§5.11) describe PA/68 code only. A foreign call is an action whose effects the language cannot see; everything it may do must be **declared** at the interface, and the declaration is checked where it can be and recorded where it cannot.
2. **Nothing crosses the boundary implicitly.** No PA/68 value acquires a foreign representation, and no foreign value becomes a PA/68 value, except through the mode mapping of §3 at a declared hole.
3. **Conservative by default.** An undeclared property is the unsafe one: a foreign call is a shared, blocking, possibly failing effect unless its declaration says otherwise (§5).
4. **Bootstrap neutrality.** The surface syntax is that of the formal hole of the Lindsey–Boom modules proposal as GNU Algol 68 implements it, so stage-0 sources use the final syntax (§9).

---

## 2. Formal holes

### 2.1 Syntax

```text
formal-hole        ::= NEST [ hole-mark ] language-indicant "row-of-character denotation" [ pending-part ]
hole-mark          ::= PURE | BLOCKING                          -- §5.2, §5.3
language-indicant  ::= C | PA68                                  -- contextual bold words
pending-part       ::= PENDING unit | PENDING ( unit { , unit } ) -- §4.4 (revision of 2026-12-13); PENDING is contextual
```

A formal hole is a **unit** and may occur in a **strong position only**; its mode is the mode required by that position (`E-FFI-1` elsewhere). `C` and `PA68` are contextual bold words (companion document M §2): they are language indicants only directly after `NEST` or a hole mark and remain ordinary indicants elsewhere. `BLOCKING` is likewise contextual. `PURE` is the reserved extension word; a `PURE` hole is extended-profile material. `PENDING` is likewise contextual: the bold word
begins a pending part only directly behind the denotation of a hole, and is an ordinary indicant elsewhere (a hole is no
operand, so nothing else can stand there).

The denotation names the foreign entity:

| Language | Denotation | Meaning |
|---|---|---|
| `C` | `"symbol"` | the C object or function `symbol`, accessed as a **value**: for an object, its current value is yielded at each elaboration; for a function, a routine value that calls it |
| `C` | `"&symbol"` | the C object `symbol` accessed as a **name** (the required mode shall be `REF M` with `M` mappable) |
| `PA68` | `"intrinsic name"` | a runtime intrinsic of §6 |

The denotation of a `C` hole is a C identifier (letters, digits and underscores, no digit first), with `&` before it for a name; anything else is rejected (`E-FFI-9`): the text goes to the linker as it stands.

The programmer is responsible for the correspondence between the required mode and the foreign entity's type; the compiler checks only that the required mode is mappable (§3). A mismatch is undefined behaviour outside the language, and the manifest records that such programs have no compatibility guarantee.

```algol68
PROC (INT, REF [] CHAR, INT) INT c write = NEST C "write";    # the required mode is the hole's mode #
REF INT c errno = NEST C "&errno";                              # a name onto a C object #
INT c stdin fileno = NEST C "stdin_fileno";                      # the value of a C object #
```

A hole in an identity declaration is elaborated **once**, when the declaration is; `c stdin fileno` above is the value of the C object at that moment. A hole in a routine text is elaborated at every call of the routine.

An object is one the linker knows by its symbol. An object that every thread has for itself is none (`errno` is not even a symbol in the C library; the intrinsic of §6 yields it), and neither is a C array: its name would need bounds, which C does not say (a pointer to its first element with a number beside it is §3.1's way). The name of an object has the scope of the program. The value read through a name is the bytes as they are: where the C side keeps a truth value as another byte than 0 or 1, the value of the object taken by a hole without `&` is `TRUE` and one thing, as the result of a function is, and what a name yields is not defined. An assignation to an object stores the value, and where its destination is written as the identifier of the object's name (an identity declaration of the hole, `REF S obj = NEST C "&symbol"`, the hole also in a closed clause or a cast) or as a selection from it (`f OF obj`, `g OF f OF obj`), the bytes of the object's C representation that are no value (the padding of its structures, the six bytes of a `long double` behind its ten: §3.1) are zeros afterwards, the whole object's, on every engine: a C function that compares or sums the bytes of its object sees zeros there (D72, as the owner decided it on 2026-11-27). That is decided by how the destination is written. A name of the object that travels (another identity of it, a parameter, a variable of names, a routine that assigns through a name it was given) is an ordinary store: the bytes hold afterwards what the value's storage had, or what they held, and nothing is promised of them; no other store pays. A C object is no row (no subscript of one). An object in storage that cannot be written is not written by any of this: the assignation faults before. The price where it applies is a call of the runtime behind the assignation: 1.5 ns natively and 1.1 ns through C for a structure of sixteen bytes, 1.4 ns natively and 2.8 ns through C for a long real, 7 to 9 ns for an object of eight runs of such bytes whatever field is assigned (every run of the object is looked at) (10^7 assignations, X153); every other store is the text it was.

### 2.2 Routine holes

When the required mode is a routine mode `PROC (P1, …, Pn) R` (or `PURE PROC …`, §5.2), the hole yields a routine value whose call passes the actual parameters by the mapping of §3 and yields the mapped result. Parameter and result modes shall all be mappable (`E-FFI-2`). A hole of a parameterless routine mode `PROC R` maps a C function of no arguments.

---

## 3. Mode mapping

### 3.1 Mappable modes

| PA/68 mode | C type (LP64 platform ABI) | Notes |
|---|---|---|
| `VOID` (result only) | `void` | |
| `BOOL` | `bool` | `TRUE`/`FALSE` ↔ nonzero/zero on input (of a result only the byte of the `bool` counts; likewise a byte the function wrote where a truth value was lent, §3.2), 1/0 on output |
| `CHAR` | `uint32_t` | Unicode scalar value (D5); not a byte |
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
| `LONG REAL` (`REAL80`) | `long double` | the x87 extended format, the platform's `long double` (D29) |
| `FOREIGN` (§4.3) | `void *` | opaque handle |
| `STRUCT (f1, …, fn)` of mappable fields | `struct` with the platform's layout and padding | passed and returned by value as the ABI prescribes; the padding is zeros for the function (below) |
| `REF M`, `M` mappable scalar or structure | `M *` | borrowed for the call (§4.1) |
| `[] M`, `M` mappable scalar, as a **parameter** | three parameters `M *elements, size_t length, ptrdiff_t stride` | stride in elements; the row is borrowed (§4.1); `STRING`/`[] CHAR` therefore pass as `uint32_t *, size_t, ptrdiff_t` |
| `REF [] M`, `M` mappable scalar, as a parameter | the same triple | the foreign code may write the elements |
| `PROC (P…) R` or `PURE PROC (P…) R`, as a parameter | `R (*)(P…)` | a callback trampoline (§4.4): each `P` a mode with a C type or `REF M` with `M` one (a pointer C gives), `R` `VOID` or a mode with a C type; no row, routine or name result (`E-FFI-2`); a hole marked `PURE` takes `PURE PROC` parameters only (`E-FFI-14`) |

An integral argument narrower than a register is extended to the whole register as its C type says (sign or zero): more than a C compiler promises, so that a callee which reads more than its parameter's type sees the same from every engine. Of a result only the bits of its C type are read.

**The bytes that are no value.** A C representation has bytes in which no value lies: the padding between and behind the fields of a structure, a structure that is a field included, and the six bytes of a `long double` behind the ten of the x87 format. A C function sees **zeros** there in everything it is given at a call: in a structure given by value (in its registers and in its words on the stack), in a `long double` given by value, in what a name refers to, in the elements of a row that is lent. That is more than a C compiler promises of a caller, and the same from every engine, so that a function which compares, sums or writes out the bytes of what it is given (`memcmp`, a checksum, `write`) has a meaning. Only such a call pays for it. A value is cleared in the copy that is handed over. What is lent is the program's own storage and is written where it lies, before the call: the bytes are part of no value, so nothing in the language reads them, and storage that is clean already is read and not written. A call whose parameters have no such bytes is the call it was. Outside the promise: the bytes of a register behind the end of a structure whose size is no multiple of eight (they are no part of its representation), what a function returns or leaves in lent storage (taken as it comes), and an object of C's, which is not written at a call (§2.1; an assignation to it by its identifier leaves zeros there).

A structure maps when every field maps, a structure among them; its C type is the `struct` of the fields' C types in their order. `COMPL` is the structure of its two parts (RR 10.2.2.f) and so the C structure of two doubles, which the platform's convention treats as it treats C's `double complex`, both ways; `SHORT COMPL` and `float complex` likewise. A `LONG COMPL` is `long double complex` as an argument only: C returns that type on the x87 stack and a structure of two long doubles in memory. A row of structures is no parameter. C takes an array of structures as a pointer to the first with their number beside it: that is a name of the row's first element and an integer (§12 says what the reference engine does with it). Written as a subscripted row (`c (row[1], n)`), such a name hands the function the row: the bytes that are no value are zeros in every element of it, the elements before the one named included. That is a pass over the row at every such call: 0.22 to 0.45 ns an element where an element has one run of at most eight such bytes (a long real, a structure with one gap), 1 to 3 ns with a longer run or several, and 5 ns where every element has to be written; a row that is clean is only read. It concerns rows of long reals and of structures with padding; a row of truth values, or of structures that hold one, lent so pays a pass of its own behind the call (§3.2). A loop that gives each element of a long row to a function so pays a pass over the row for every element: for a row of 10^5 padded structures 2.2 s on top (measured: 22 µs a call where 22 ns were). A name that reaches the call another way is one element: `REF S e = row[i]; c (e)` is the way to give one element of a long row, and the function then reads no other. The compiler decides this on the program as it is written, for every element mode, and every engine lends by that decision, with and without the optimiser (§12).

The reals below binary32 (`SHORT SHORT REAL`, `SHORT SHORT SHORT REAL`: FP8, FP4) have no C type, the `LONG LONG` modes are the `LONG` ones (D29), and every other mode is **not mappable**. In particular these never map and are rejected with `E-FFI-2`: `REF FLEX …` (its descriptor may be replaced), unions, `FORMAT`, `FILE`, `CHANNEL`, `SEMA`, `FUT`, `PURE PROC` and `PROC` *values* (as opposed to callback parameters), multi-dimensional rows, rows as results, routines with non-mappable signatures, `REF REF …`.

### 3.2 Direction

**What a function writes into a value is lost (D83, X139).** A row parameter whose mode is no name may be read and is
not to be written. Where a C function writes into it all the same, the write is lost, on every engine: the compiled
engines hand over a copy of the elements unless the value is fresh for the call, made for the argument and held by
nothing else (the snapshot a dereferencing makes of what a name refers to, a row display, either taken by this call
alone), and the reference engine always works on a copy. So no value and no variable of the program shows behind the
call what the function wrote, whatever the value is: a denotation (which may lie in storage that cannot be written), a
trim, an identity of a variable's value or of a display, a parameter of a routine, a variable's value that the
optimiser keeps in a slot (X153: the review's F1 and F2; X139 had copied only what was not the program's own). One
predicate decides, on the code the optimiser has left, and its default is a copy: a value made once before a loop and given to a call inside it is copied at every turn (no
label may stand between the value and the call; the second review of X153 found such values handed over as they were
under `--opt`). The copy costs about 2 ns a call for
a row of one or eight characters and 23 ns for one of a thousand, natively and through C, with and without the
optimiser (10^6 calls; the copy of a denotation, made element by element before, is one block copy now: 26 ns for a
thousand characters where it took 1.2 µs; a thousand integers 50 ns, 10^5 of them 13.5 µs, the memory's speed; a
column of a matrix value, its elements apart, 0.29 µs for a thousand integers). So it is for a function marked `BLOCKING` (§5.3): the copy is made before
the thread leaves the pool's count for the call, and given back when it has come back. A function that is meant to write is declared with a name parameter (`REF [] M`, or
`REF M` where the function takes a plain pointer: `row[1]` lends the whole row) and given a name of the program's own
storage (§9). After a call, a truth value behind a name is made 1 where the function left a byte other than 0 or 1,
and is not written otherwise: the name of a C constant may be given to a function that reads it. So is every truth
value of a row lent whole (a name of its element written as a subscripted row, §3.1), of every element and every
dimension: a pass over the row behind every such call, as for the bytes that are no value before it (X153; the
compiled engines made the named element alone 0 or 1, so that `b` and `NOT b` both held of another one). The pass takes 0.6 ns a truth value a call (0.6 µs for a row of a thousand, 0.6 ms for a
matrix of a thousand by a thousand), and a loop that gives each element of a long row of truth values to such a
call pays it for every element: 5 s on top for a row of 10^5, where 5 ms were, as for the padded structures of §3.1.

Scalars and structures are copied in both directions. A row or name parameter is **borrowed**: the foreign code receives the address of the element storage or location and may read it, and write it when the parameter mode is a name; the PA/68 program observes the writes after the call returns (the call is a sequence point; §5.1). No mapping yields a PA/68 row or name created by foreign code: foreign memory enters the language only as a `FOREIGN` handle or by copying through intrinsics.

### 3.3 Platform modes

Programs that must compile for more than one mapping (today: the ga68 bootstrap of §9 and PA/68 itself) use **platform modes** declared in one place, as in the bootstrap sources: `MODE TINT = INT` where the C `int64_t` is wanted, with a per-host definition of `TINT`. The manifest lists the platform modes.

**Fixed-width names (decision D29).** The foreign interface's prelude declares the modes of the numeric ladder (manifest §2) under the names foreign declarations use, as mode declarations and therefore the same modes: `INT8` = `SHORT SHORT SHORT INT`, `INT16` = `SHORT SHORT INT`, `INT32` = `SHORT INT`, `INT64` = `INT`, `INT128` = `LONG INT`; `BITS8` … `BITS128` likewise; `REAL32` = `SHORT REAL`, `REAL64` = `REAL`, `REAL80` = `LONG REAL`, `REAL8` = `SHORT SHORT REAL`, `REAL4` = `SHORT SHORT SHORT REAL`. A C `int` is `INT32`, a `long` and a `size_t` are `INT64`, a byte is `BITS8` on x86-64 Linux; the names say so where `SHORT SHORT INT` would not. The standard prelude declares them (`rt/prelude/gen_standard.py`), since it is the one prelude every unit sees.

---

## 4. Ownership, lifetime and re-entrancy

### 4.1 Borrowing

The storage behind a borrowed parameter is valid from the moment the call begins to the moment it returns. The foreign code shall not retain its address (`E-FFI-3` cannot be checked; the manifest classifies retention as undefined). PA/68's collector is **nonmoving** for all storage that can be borrowed (Foundation §8.3 permits either; this document requires nonmoving for mappable rows and locations). Should a moving collector ever be adopted, borrowed storage shall be pinned for the duration of the call and the pinning recorded in the runtime ABI.

A borrowed name is not obtained from a transient name (Foundation §2.2): the name of an element or of a part of a flexible row is used where it stands and not handed on (RR 2.1.3.6.c), so `c (flexible[1], n)` is refused (`E-MODE-145`). An element of a flexible row is given to a C function as a value, or from a fixed row that took the elements.

### 4.2 Memory the foreign side owns

Memory allocated by foreign code is never managed by the collector and is never a PA/68 name. It is referred to through `FOREIGN` handles and released by the foreign code (or by an intrinsic that frees it, §6).

### 4.3 The `FOREIGN` mode

```algol68
MODE FOREIGN = STRUCT (BITS address);
```

A `FOREIGN` value is an opaque handle: a C pointer or token as a bit pattern. It is a structure, not a plain `BITS`, so that it is a distinct mode for identification and overloading and cannot be confused with, added to or shifted like a bit pattern; it is **shareable** (Foundation §5.2) because it contains no name, which is harmless: nothing in the deterministic subset can follow a handle, since every foreign call is ineligible there (§5). `NIL` has no `FOREIGN` form; the null handle, whose address is `16r0`, is provided as `null foreign`. The standard prelude declares the mode and the handle; a structure of one field has no display, so a program that must make a handle of an address it holds assigns the field of a variable (`FOREIGN h; address OF h := bits`).

### 4.4 Callbacks

*Revised on 2026-12-13 (X215, the owner's decision D120); the text of Draft 1 is kept at the end of this section.*

A routine value passed where a routine parameter of a C function is required is exposed to the foreign code as a C
function pointer through a **trampoline** made for that call: a stub of code the runtime holds, which leads to an
adapter the compiler writes for the routine's signature, which calls the routine with its environment. The trampoline is
valid for the duration of the call that passed it; it ends when the call returns. A foreign function that keeps the
pointer and calls it later calls an ended trampoline: the process ends with a diagnostic and status 70, as at a trap in
foreign code (§5.5), unless the stub has been taken again by then, which the runtime does only after a thousand and
twenty-four others have ended (the behaviour remains undefined). A program that must hand a callback to foreign code for
longer (an event loop, a comparison function kept in a table) creates a durable trampoline with the intrinsic `callback`
(§6), which yields a `FOREIGN` handle (the function pointer) whose lifetime the program ends explicitly with `release
callback`. The two intrinsics are declared by the program, one routine text of an identity declaration for every
signature it hands over (`PROC durable = (Handler h) FOREIGN: NEST PA68 "callback"`; an operation declaration is
`E-FFI-15`), and are the two intrinsics a program may name (§6). A
durable trampoline keeps its routine value and environment alive for the collector; where the routine's environ has
ended when C calls it, the call fails with `F-scope` (the rule of event routines, D74); a call after `release callback`
is the diagnostic of an ended trampoline, and a call that was on its way when the trampoline ended (C had called the
pointer on another thread) runs the routine it called. `release callback` given a handle that is no durable trampoline that lives
(released already, made by no `callback`, the trampoline of a call that C kept) fails with `F-implementation`; the stub
of a durable trampoline is given to no later trampoline (sixteen bytes of a page of stubs a durable trampoline, for the
life of the process), so a handle released already names no other trampoline however many have been made since; a
program that makes durable trampolines without end (a million take 32 MB) ends with `F-resource-exhaustion` where the
system gives no more pages, never with a stub given out again. A
durable trampoline may be called during any foreign call of the program, by any C function the handle reached; where
a task calls it (a pure C function called in a deterministic body), its routine must be pure, and a routine that is not
fails with `F-implementation` at that call (the front end cannot see through `FOREIGN`). `callback` may have a pending
part, which is that of its parameter. The intrinsics are named by `NEST PA68`, a bold word with digits: a program that
declares them is written in PA/68's own dialect, not under `--gnu`.

A **name** that C gives a callback (a parameter `REF M`: a pointer) is a name of C's storage with the scope of the
callback's call, on every engine: kept beyond the callback it is `F-scope`, also where it names storage of the program's
own that the call was lent (the program's own name of that storage keeps its own scope). Two names of one storage are
one name (`IS` holds, and what is written through one is read through the other). A truth value that C passes, also as
a field of a structure passed by value, is 0 or 1 for the routine (nonzero is `TRUE`); reading one through a name that
is neither 0 nor 1 yields what it yields (§2.1).

A routine given to a call is called by that call's own logical task: a C function that calls it on another thread the
runtime knows (a worker), in another constituent or from another task's call ends the process with a diagnostic and
status 70, as a call after the call's return does; it never runs the routine elsewhere. A thread the runtime does not
know is served by the main thread (§4.5).

A callback runs on the logical task that made the foreign call, inside the foreign call's cancellation-free region
(§5.4): its polls are no cancellation points, nor are those of the tasks it creates (a cancellation from outside stops
at the callback's boundary; a group the routine began is cancelled by its own outcomes only); the task is cancelled,
where it is, at the call's return. It may use the
full language its task may use (the user task and a constituent everything; a task of a deterministic body a pure
routine). A wait inside it that only the call's return could end (a future whose computation waits for the C function,
a lock the C function holds) waits for ever; the deadlock policy of Foundation §4.3 reports only what the runtime sees.

**Outcomes that would leave through the C frames.** A jump from a callback to a label outside it, a failure, and a stop,
whose way out leads through the frames of the C function, wait until the foreign call returns: no C function is left in
the middle (it may hold locks, buffers, threads that hold storage it was lent). Meanwhile the callback yields its
**pending value** to C, and so does every callback that C calls while the outcome waits, without running any PA/68 code.
When the call has returned, the jump goes on (where it may wait at the next call out), the failure or the stop takes its
course. A jump to `fin` and a stop that revokes or writes the books (D70, D114) wait likewise: the postludes and the
books run behind the call's return, never while the C function is in the middle. Where several outcomes would wait, the
first one does and the others are discarded (as for a parallel clause).
The pending value of a routine parameter is given by the hole's **pending part** (§2.1), one unit for each routine
parameter of the C function in their order: a unit of the routine's result mode made of denotations, of the identities
and operators of the standard environment and of closed, serial and choice clauses of such units (`PENDING (1 + 2) *
3`, `PENDING (TRUE | 1 | 2)`), so that it needs no environ (it is elaborated where the call is
made); it is given for a routine that yields a scalar, and zeros are the pending value where none is given (a structure
yields its zeros, `VOID` nothing). For a comparison function zero means equal; for the many C interfaces that read
nonzero as "stop", the binding says so:

```algol68
PROC (INT, PROC (INT) INT32) INT for_each = NEST C "for_each" PENDING SHORTEN 1;   # a jump out of the routine stops the loop #
```

A pending part where it does not fit (on another hole, more units than routine parameters, a unit that needs an
environ, a routine that yields `VOID` or a structure) is `E-FFI-16`. A compiler may warn about a jump out of a routine
that is given to C; it never refuses one. A C function that calls its callback until the callback says stop, and to
which the pending value does not say it, never returns: the program waits.

*Draft 1 read:* "A routine value passed where a mappable `PROC` parameter is required is exposed to the foreign code as a
C function pointer through a trampoline that the runtime generates for the routine value's code and environment. The
trampoline is valid for the duration of the call that passed it; retaining it is undefined. [...] A callback runs on the
logical task that made the foreign call, inside the foreign call's cancellation-free region (§5.4). It may use the full
language; it shall not await a future whose completion depends on the current foreign call returning (such a program
deadlocks, and the deadlock policy of Foundation §4.3 reports it)."

### 4.5 Re-entrancy

*Revised on 2026-12-13 (X215, D120).* Foreign code may call PA/68 only through trampolines. Foreign code may run on threads
the runtime does not know; a trampoline invoked from such a thread runs its routine as a **fresh logical task on the
program's main thread** (Foundation §8.1 lets a logical task be a fiber), at the main thread's next poll or wait, while
the calling thread waits for the result. So the memory-model obligations of Foundation §4.4.4 hold by construction: the
callback's accesses interleave with the program's at a poll, between inseparable actions. A foreign call during which
other threads call back waits for an external event and is marked `BLOCKING` (§5.3): the main thread goes on and serves
the callbacks meanwhile; a program that does not mark it waits for ever (it loses progress, never memory safety). A
trampoline invoked on the helper thread that runs a constituent's call marked `BLOCKING` (§5.3) runs in that
constituent, which comes back to the main thread for the callback and goes back to the same helper behind it. A failure
in a callback of a thread the runtime does not know is a program failure (Foundation §8.8: nothing awaits that task); a
jump out of it is `F-scope` (the routine's environ is another task's). While a durable trampoline lives, a program whose
tasks are all blocked waits for a callback without a deadlock report (Foundation §4.3: an external event can unblock it).

*Added on 2026-12-14 (the second review of X215).* A call of such a thread holds its trampoline while it waits and runs:
however many trampolines end meanwhile, it runs the routine it called (a durable one released meanwhile included, its
environ asked as at any call), and a trampoline of a call whose call has returned meanwhile is the diagnostic of an ended
trampoline. A callback of such a thread that is switched away from, raised behind a `DOWN`, or whose call marked
`BLOCKING` has come home, runs again at the main thread's next poll or wait; a poll switches to such callbacks only, so
the constituents of a parallel clause keep their order. What the callback wrote is written out before its thread goes
on. A request that the main thread cannot serve yet (it runs a task, or a session is between two inputs) costs the
program's polls nothing. In a session, an input that fails or stops answers the requests it serves, and those that come
until its calls have returned, with their pending values without running them; a request that comes between two inputs
waits for a later input's polls and waits. An input that fails or stops while constituents of its parallel clauses are
inside callbacks (halted at a `DOWN` there, say) ends them first: each runs again with its end pending, its callbacks
yield their pending values and its C functions return; then the failure is told and the session goes on. No C function
is left in the middle in a session either.

*Draft 1 read:* "Foreign code may call PA/68 only through trampolines. Foreign code may run on threads the runtime does
not know; a trampoline invoked from such a thread is **attached** by the runtime to a fresh logical task for the duration
of the callback (Foundation §8.1 permits this), with the memory-model obligations of §4.4.4 applying to every access the
callback performs."

---

## 5. Effects, eligibility and scheduling

### 5.1 Default effect class

A foreign call has, by default, the effect classes **shared read/write**, **transput**, **blocking** and **failure** (Foundation §6.1). Consequently it is not an eligible primitive (§5.12), it may not be called inside a deterministic body or a `PURE` routine text (`E-EFF-4`), and the optimiser treats it as a full barrier: no PA/68 access to a potentially shared location may be moved across it, and every potentially shared location is considered written by it. A call is a sequence point for borrowed storage (§3.2).

### 5.2 Trusted pure holes

```algol68
PURE PROC (REAL) REAL c sin = NEST PURE C "sin";
```

A hole marked `PURE` in a strong position of a `PURE PROC` mode yields a routine value with a **trusted** purity contract (Foundation §6.3): the programmer asserts that the foreign function reads only its arguments, writes only storage reachable from them, has no other effect, and is deterministic for equal arguments. The compiler cannot verify this; it records the contract as `trusted` in the interface, that of a routine whose checked text applies the hole as `verified-over-trusted` (companion document M §5.2, §5.3), and the function's name in every object and program whose text has the hole.

Restrictions: the mark is required — a plain hole in a `PURE PROC` position is rejected (`E-FFI-4`), so that qualification is never accidental; a `PURE` hole in a position that is not a `PURE PROC` mode is rejected (`E-FFI-5`); `BLOCKING` and `PURE` exclude each other (`E-FFI-6`).

### 5.3 Blocking calls

A hole marked `BLOCKING` declares that the call may wait for an external event (file, device, network, sleep). The scheduler shall not let such a call occupy a worker when that could prevent runnable logical tasks from progressing (Foundation §8.2): it may execute the call on a helper thread and suspend the logical task until it returns. A blocking call's parameters are borrowed for the whole wait. A call not marked `BLOCKING` is assumed to return promptly; a program that lies loses only progress guarantees, never memory safety.

### 5.4 Cancellation

A foreign call is a **cancellation-free region**: a logical task inside one is not cancelled (Foundation §8.6) until the call returns; the cancellation point is the return. Termination by jump of a parallel-clause constituent blocked in a `BLOCKING` call (Foundation §4.3) interrupts the call where the operating system permits (the runtime documents the mechanism) and otherwise waits for its return.

### 5.5 Failures inside foreign code

Foreign code has no failure outcomes. A trap in foreign code (invalid access, arithmetic fault) is not a PA/68 failure of class `implementation`: the runtime's handlers report the position of the enclosing hole if they can and terminate the process with a diagnostic; no postlude runs (companion document M §3.4). Error reporting by convention (return values, `errno`) is the program's business; `errno` is available as the intrinsic `errno`, read on the calling logical task immediately after the call, before any scheduling point.

---

## 6. Runtime intrinsics (`NEST PA68 "…"`)

Intrinsics are the fixed-name, fixed-semantics operations through which the PA/68-written runtime reaches the hardware layer (plan §3.8). They are eligible primitives only where this table says so. Names are case-insensitive bold-free strings; the catalogue is versioned with the runtime ABI.

| Intrinsic | Mode | Semantics | Eligible |
|---|---|---|---|
| `atomic load int`, `atomic load bits` | `PROC (REF INT) INT`, `PROC (REF BITS) BITS` | sequentially consistent load | no |
| `atomic store int`, `atomic store bits` | `PROC (REF INT, INT) VOID` … | sequentially consistent store | no |
| `atomic cas int`, `atomic cas bits` | `PROC (REF INT, INT, INT) BOOL` | compare-and-swap, yields success | no |
| `atomic add int` | `PROC (REF INT, INT) INT` | fetch-and-add | no |
| `fence` | `PROC VOID` | full memory fence | no |
| `thread start` | `PROC (PROC VOID) FOREIGN` | start an operating-system worker thread running the routine (a durable trampoline); runtime use only | no |
| `thread park`, `thread unpark` | `PROC VOID`, `PROC (FOREIGN) VOID` | futex-style wait and wake | no |
| `fiber new` | `PROC (PROC VOID, INT) FOREIGN` | allocate a stack of the given size and a context for a logical task | no |
| `fiber switch` | `PROC (FOREIGN) VOID` | transfer control to the fiber; returns when switched back | no |
| `fiber free` | `PROC (FOREIGN) VOID` | release a finished fiber | no |
| `raw alloc`, `raw free` | `PROC (INT) FOREIGN`, `PROC (FOREIGN) VOID` | unmanaged memory for the hardware layer; never a PA/68 name | no |
| `gc alloc` | `PROC (INT, INT) FOREIGN` | managed allocation of size and layout descriptor (runtime ABI); used by generated code only | no |
| `clock monotonic`, `clock real` | `PROC LONG INT` | nanoseconds | no |
| `stdin`, `stdout`, `stderr` | `INT` | descriptors | — |
| `read bytes`, `write bytes` | `PROC (INT, REF [] SHORT SHORT BITS) INT` | descriptor transfer of bytes, `BLOCKING` | no |
| `open file`, `close file`, `seek file` | per the runtime ABI | `BLOCKING` | no |
| `environment` | `PROC (STRING) STRING` | variable lookup | no |
| `arguments` | `PROC [] STRING` | command line, element 1 the program | no |
| `spawn` | `PROC ([] STRING, INT, INT, INT) INT` | start a process with descriptors; yields a handle | no |
| `wait process` | `PROC (INT) INT` | exit status, `BLOCKING` | no |
| `errno` | `PROC INT` | last error of the calling task | no |
| `exit` | `PROC (INT) VOID` | terminate the program after Foundation §8.9 shutdown | no |
| `callback`, `release callback` | `PROC (P) FOREIGN` with `P` a routine mode that maps as a callback (§3.1), the body of a routine text of the program's, one for every signature (`PROC durable = (Handler h) FOREIGN: NEST PA68 "callback"`); `PROC (FOREIGN) VOID` | durable trampolines (§4.4); the two intrinsics a program may name (`E-FFI-8` does not apply to them; another shape is `E-FFI-15`) | no |
| `utf8 of`, `string of utf8` | `PROC (STRING) [] SHORT SHORT BITS`, `PROC ([] SHORT SHORT BITS) STRING` | conversions between the UCS-4 internal representation and UTF-8 bytes; pure functions | yes |

No intrinsic is in the Report's standard environment; they are reached through the library prelude (Foundation §9.4) by the runtime and by the `SYSIO` module, and user programs use the standard environment instead, except `callback` and `release callback`, which a program declares for every signature it hands to C for longer than a call (§4.4; D120).

---

## 7. Linking and libraries

A packet declares the foreign libraries it needs with the pragmat `PR link "name" PR` (one library name per pragmat, as the host linker resolves it). The requirement is recorded in the packet's interface description (companion document M §5.2) and propagated to every program accessing the module, so that the toolchain links the library without user intervention. Holes resolve symbols at link time; an unresolved symbol is a link error, not a PA/68 failure.

The name is the one the linker's `-l` takes (`m` for `libm`): letters, digits and the characters `_ . + -`, the last three not at its beginning (an option of the linker is no library). The word is `link`, in small letters or in capitals. A pragmat that begins with the word and names no library in this form is rejected (`E-FFI-10`). Where the libraries lie is said on the command line: the directories of `-L`, in their order, before the system's own. A library that is not found is a link error like an unresolved symbol: the program is not built, and no engine runs anything of it. The system's linker decides for every engine, also for those that load a program's libraries into their own process (§12): which file a library's name names, as the linker's `-l` reads it (a shared object, a script for the linker, an archive), whether every library and every symbol is there, and which definition a symbol is bound to (that of the first library named that defines it). The libraries' own calls and objects are bound by the same rule, a library's calls of its own functions included, on every engine: the preloaded libraries first, then the program's in the order named, the C library, the libraries' dependencies (§12 says where an engine that has loaded the C library before them cannot do as a linked program does). Every library named is part of the program, whether or not the program calls a function of it (its constructors run before the program, in the order the system runs a linked program's), and they may be named in any order: a library may need one named before it or after it. The C library and its companions are found on every engine, as the linker finds them (`pthread`, `dl`, `rt`, `util`, `m`, `gcc_s`). An unresolved symbol is a symbol of any hole of the program, also of one in a routine that is never called (the names PA/68's own runtime exports are the implementation's: §12). A hole cannot name a thread-local object (`errno`, a library's `__thread` variable): it has no single address, and every engine refuses such a hole as it refuses an unresolved symbol (X235: a reading of this companion, open to lifting). The directories of `-L` are where a library's own dependencies lie too (a library linked without a run path finds its dependency beside it, on every engine). A member of an archive is linked as a linked program links it, its own definitions bound in it (a hidden function too, whatever another library exports under its name). A program can use an archive whose members are position-independent code of a shared object (`-fPIC`), or code compiled as the C compiler compiles by default (`-fPIE`) as long as it reads no data of another library (`stderr`, `optind`) and has no thread-local variable of its own: such code only an executable can hold, the engines that load a program's libraries cannot, and every engine refuses it with a line that names the member and says to compile it with `-fPIC`. Foreign code against the names PA/68's runtime keeps for itself is not supported: a library that needs one (a plug-in that calls `pa68_sys_flush_fd`) is refused on every engine with a line that names the name (the engines cannot meet such a need alike). A hole cannot name a symbol of the forms the compilers give a program's own routines, frames and tables (`pa_r1`, `pa_a1_r2`, `r1`, `pa68m_...`: `E-FFI-17`): the program's own definition would answer it. An object given to the link of `pa68nc` or `pa68cc` that is no PA/68 object (a C object) is linked with the program and counts for what the libraries need (by its symbols: the engines' question makes no relocation of it); a hole onto a symbol it defines is refused, with a line that names the object, because the engines that load a program's libraries cannot see an object: put it into a library and name the library in a link pragmat. A hole's symbol and a library's name have fewer than 4096 characters (`E-FFI-9`, `E-FFI-10`).

---

## 8. Determinism hazards

Foundation §5.12.3 requires that an eligible elementary function yields identical bits in every engine. A `trusted pure` hole onto the C library's `sin` breaks this promise unless every engine calls the same library code: a C backend must therefore compile calls to foreign functions **without builtin folding** (`-fno-builtin` or per-function equivalent), since gcc folds `sin (1.0)` at compile time with correctly rounded arithmetic while the library's runtime `sin` is not correctly rounded. The roadmap replaces the C library's elementary functions by PA/68 implementations with documented, correctly rounded results (plan WP L); until then, the manifest lists the library and version whose results define `sin`, `exp` and the others.

---

## 9. Worked examples

```algol68
# a system call through the C library; the buffer is passed as a name onto its first
  element, because write expects a plain pointer, not the (pointer, length, stride) triple a
  row parameter would produce #
PROC (INT32, REF BITS8, INT) INT c write = NEST BLOCKING C "write";
[] BITS8 bytes = utf8 of ("hello" + REPR 10);
REF [] BITS8 buffer = HEAP [1 : UPB bytes] BITS8 := bytes;
INT written = c write (1, buffer[1], UPB bytes);     # the foreign code reads past the first element: the programmer's responsibility #

# a function meant to write into a text (void fill (uint32_t *e, size_t n, ptrdiff_t stride)): declared with a name,
  given a variable of the program's own; what it wrote is the variable's (D83).  Given a value, as fill ("abc"), the
  writes would be lost #
PROC (REF [] CHAR) VOID c fill = NEST C "fill";
[1 : 16] CHAR buffer;
c fill (buffer);

# wrapping qsort with a callback; the comparison routine is a trampoline for the call #
MODE CMP = PROC (REF INT, REF INT) INT;
PROC (REF INT, INT, INT, CMP) VOID c qsort = NEST C "qsort";
PROC ascending = (REF INT a, REF INT b) INT: SIGN (a - b);
REF [] INT data = HEAP [1 : 1000] INT;  # ... fill data ... #
c qsort (data[1], UPB data, 8, ascending);

# an intrinsic used by the runtime's scheduler #
PROC (REF INT, INT, INT) BOOL cas = NEST PA68 "atomic cas int";
INT level := 0;
WHILE NOT cas (level, 0, 1) DO SKIP OD;    # acquire #
```

---

## 10. Diagnostics

| Code | Meaning |
|---|---|
| `E-FFI-1` | formal hole in a position that is not strong, or whose required mode cannot be determined |
| `E-FFI-2` | required mode, parameter or result mode not mappable |
| `E-FFI-3` | (documented, not checkable) foreign retention of borrowed storage |
| `E-FFI-4` | unmarked hole in a `PURE PROC` position |
| `E-FFI-5` | `PURE` hole in a position that is not a `PURE PROC` mode |
| `E-FFI-6` | `PURE` and `BLOCKING` on the same hole |
| `E-FFI-7` | unknown language indicant or unknown intrinsic name |
| `E-FFI-8` | intrinsic used outside the library prelude or the runtime (user packets), `callback` and `release callback` excepted |
| `E-FFI-9` | the denotation of a `C` hole is not a C identifier (with `&` before it for a name) |
| `E-FFI-10` | a `link` pragmat that names no library in the form of §7 |
| `E-FFI-11` | `BLOCKING` where the standard prelude given has not the two routines the call is made between (`pa68_blocking_begin`, `pa68_blocking_end`): the mark cannot be kept, and the call is not made without it |
| `E-FFI-12` | `BLOCKING` on a hole that is no C function required as a routine (an intrinsic, an object) |
| `E-FFI-14` | a routine parameter of a hole marked `PURE` that is no pure routine (`PURE PROC`): a pure C function calls back on the task that calls it (§4.4) |
| `E-FFI-15` | an intrinsic `callback` or `release callback` of another shape than the body of a routine text of one parameter that an identity declaration declares (not an operation's), a routine whose signature maps as a callback, yielding `FOREIGN`, respectively of one `FOREIGN` parameter yielding `VOID` (§6) |
| `E-FFI-16` | a pending part that does not fit: on a hole that is no C function given routines, more units than routine parameters, a unit that needs an environ, a routine that yields `VOID` or a structure (§4.4) |
| `E-FFI-13` | a vector kernel of the runtime (`pa68_vec_...`, an intrinsic of the standard prelude whose name begins with `vec`) applied in a unit that is no module of the installation's library (read from no file, or from a file that lies outside the directory `lib` beside the directory of a file of the standard environment, both as the kernel names them, links resolved) |
| `E-SYN-51` | a hole mark given twice (`NEST BLOCKING BLOCKING C`): a formal hole has one mark (§2.1) |

---

## 11. Bootstrap subset

GNU Algol 68 implements the formal hole `NEST C "symbol"` and `NEST C "&symbol"` with its own mapping: `INT` ↔ `int` (32 bits), `LONG INT` ↔ `long`, `LONG LONG INT` ↔ `long long`, `BITS` ↔ `unsigned int`, `REAL` ↔ `float`, `LONG REAL` ↔ `double`, `CHAR` ↔ 32-bit integer, `BOOL` ↔ `bool`, string parameters ↔ `(uint32_t *, size_t, size_t)`, structures of mappable fields, and routines of mappable signature. It has no hole marks, no `PA68` indicant, no `FOREIGN` mode and no `link` pragmat (libraries are given on the command line).

Stage-0 sources therefore (plan §4.1, `doc/bootstrap.md`):

* use `NEST C` holes only inside the `SYSIO` module and the hardware-layer bindings, written once with **platform modes** (`TINT`, `TBITS`, `TREAL` …) whose definitions differ between the ga68 variant and the PA/68 variant of the module;
* use no hole marks; the ga68 variant of `SYSIO` relies on ga68's POSIX prelude where a C signature would need `size_t` or pointers that ga68 cannot express;
* keep the final syntax everywhere else, so nothing is rewritten when stage 1 compiles the same sources with this document's mapping.

---

## 12. Implementation status (2026-11-12)

**Intrinsics.** The formal hole `NEST PA68 "name"` is the body of the standard prelude's routines and of the runtime
core's system access: the front end identifies and types holes by their position (§2.1), and each engine expands
them (about 300 named operations; `src/ir/ir.a68` has the catalogue). A hole with no expansion is a failure of class
`implementation` when elaborated. The **system layer** is the Rust library `rt/sys` with the C ABI functions
`pa68_sys_*` (memory, descriptors, files, process arguments and environment, clock); the ALGOL 68 side reaches it
through the GNU POSIX names of `ga68compat` (`fopen`, `fgets`, `fputs`, `argv`, …) so that the ga68-built stage 0 and
the stage 1 built by PA/68 share one `SYSIO` module. The catalogue of §6 under the names given there is the plan
for the time when the runtime core is no longer compiled by ga68.

**C routines (slices F1 to F4).** A hole `NEST C "symbol"` whose required mode is a routine's yields a routine that calls
the C function (§2.2), on every engine:

* parameters: a scalar or a structure of §3.1, by value; a name of one (`REF M`, a pointer; the nil name is the null
  pointer); a row of one dimension of scalars, or a name of such a row that is not flexible (the first element, the
  number of elements, the stride in elements; the row behind a nil name is no elements and a null pointer). Storage
  is borrowed for the call (§4.1): the function may read it, and write what a name refers to and the elements of a
  row behind a name;
* the result and the values themselves: every scalar of §3.1, `BOOL`, `CHAR`, the integers and words of 8 to 128 bits, `SHORT REAL`,
  `REAL`, `LONG REAL`; every structure of them, a structure inside a structure included, `FOREIGN` (§4.3) and `COMPL`
  among them; a `VOID` result; any number of parameters in the compiled engines, six integral and eight
  real ones in registers and thirty-two words beyond them in the reference engine (more is a failure of class
  `implementation` there).
  A structure travels as the platform's convention has it (System V for x86-64): of at most sixteen bytes in the
  registers of its two eightbytes' classes when each finds one, else whole in memory, at an alignment of sixteen
  when a 128-bit integer or a long double is in it; as a result in the registers of results by the same classes, a
  structure that is one long double and nothing else on the x87 stack, any other one in memory the caller provides.
  In the reference engine an undefined field of a structure given by value is zero for the function. The reference engine at its first stage, built by GNU Algol 68, computes `LONG REAL` in
  binary64 (manifest 12) and hands a long double over and takes it back rounded to that; from the second stage on
  the value passes exactly, as in the compiled engines;
* the hole is a routine of its own with the primal scope, so its value may go anywhere a routine may; a call of an
  identifier declared as a hole (`PROC (INT) INT c labs = NEST C "labs"`) is the C call itself, in place;
* the compiled engines call the function by the platform's convention (System V for x86-64), the C backend under a
  declaration of its own with an assembler label, so no header and no builtin of the C compiler take part (§8);
  the symbol is resolved when the program is linked, or when the interactive engine loads the object of an input;
* the reference engine finds the function by its name, and a generic caller hands the arguments over
  (`rt/c/pa68ffi.c`): (X235) every symbol of the program's holes is resolved before the program runs, by the system's
  linker as for a compiled program (the paragraph "Libraries" below), and one that is not found is the link error of
  §7 (until X235 it was a failure of class `implementation` at the call, and the program ran up to it); a name the
  runtime exports is looked up among the symbols of the process when the hole is called;
* the reference engine keeps a name as a cell and a row as cells, not as memory. It lays the values out in storage
  lent for the call as C has them, hands over the addresses, and takes back after the call what the function may
  have written (the call is a sequence point, §3.2). Within one call a cell has one place: a name given twice, a
  name with the row it is an element of, a row with a trim of it, a structure with a name of one of its fields,
  the structures of a row with the row of one of their fields (whose stride is then the structure's size in
  elements, as in the compiled engines). What is lent is lent the largest first, a structure before a field as
  large as itself, and a thing whose cells all lie in storage lent already, at equal distances, is that part of
  it. Two rows that share elements without one containing the other get storage each, and what the function writes into the shared elements through one of
  them is lost or kept by the order of the parameters: such a call has a meaning only in the compiled engines.
  A C function that takes a pointer to a first element and a count beside it reads and writes past the element it
  was given (§9); for that the reference engine lends the whole row when the actual parameter is written as a
  subscripted row (`c memset (bytes[1], …)`; a name of the first of several structures likewise, C's array of
  structures), and one element when the name reaches the call any other way
  (through a routine value, or held in an identity);
* an undefined value behind a name or in a row is lent as zeros (the function may be about to write it) and is
  defined after the call; an undefined value passed as a value is a failure, as everywhere;
* a row given by value is the value: the function sees a copy of the elements, as a routine of the language
  would, and what a name of the same storage has written during the call does not show in it. The stride the
  function is given is the one the engine's storage has: the row's own in the compiled engines when the row is
  behind a name (four for a column of a matrix of four columns), one for a copy and always one in the reference
  engine. A function uses the stride; it cannot expect a value of it;
* what a function leaves in lent storage enters the language as a value of the mode: a byte that is not zero
  where a truth value was lent is `TRUE` (the compiled engines make the byte one after the call, every truth byte of
  a row lent whole: X153), and a code
  that is no Unicode scalar value where a character was lent, or as a `CHAR` result, has no meaning: the
  compiled engines hold the bits, the reference engine fails the call (class `implementation`);
* the bytes that are no value (§3.1) are cleared by the compiled engines at the call, by one rule that says which they
  are (`c_value_bytes` in `src/backend/cabi.a68`): a structure in registers is masked as its eightbytes are loaded (a
  float with padding behind it is loaded as a float), a structure or a long double on the stack has the bytes
  cleared in the copy, and what a name refers to and the elements of a row that is lent are written by the runtime
  before the call, and before the bracket of a call that may wait (§5.3), looked at first and written only where
  a byte is not zero. What is not the program's is not written: a name of a newer scope than the primal one
  refers to a variable of the program; of the primal scope the program's own is what lies in a block of the
  collector's heap and on the data stack of the modules that are elaborated once (of a session: of its inputs),
  and nothing else is: not an object of a C library (§2.1; it may be a constant), not storage that a C function
  handed out the name of, also where such a name was rowed, trimmed or a field of it taken. Neither question
  takes a lock. Through C the copy of a value is made and cleared by the runtime (`pa_x_c_value`), not in the C
  text: for C the bytes between the fields are no part of a structure's value, nor the six bytes behind a long
  double of its, and a compiler that sees a copy and its clearing may hand the argument over by its fields, or
  from the variable the copy was made from, or copy a long double field with its sixteen bytes behind the
  clearing (the system's did, with the optimiser, in two generated programs of 480). What a function it cannot
  see into has written, it hands over byte for byte. A structure of more than sixteen bytes goes as an array of
  bytes of its size and alignment, a long double as a structure of itself (`tests/tools/cpad-check.py` reads the
  forms; `tests/ffi/padding.a68` and the generated calls are the judges). The reference engine has the zeros by its
  construction: every value is laid out scalar by scalar in storage of the generic caller that is zeroed when it
  is taken, a long double as ten bytes into sixteen cleared ones;
* the row behind the name of one of its elements (§3.1): the lowering writes the instruction `lend-row` with the
  row's name and the argument before a call of a C hole whose actual parameter is a name that the call itself
  takes out of a row, for every element mode (`lend_row_around`). It is the one decision of which call lends the
  whole row, made on the program as it is written (X153): the compiled engines pass over every element of that row
  where the element's mode has such bytes (they write nothing for the mark otherwise), and the reference engine
  lends the whole row where a mark before the call names the argument, one element otherwise (`op_foreign`). So
  the optimiser changes nothing there: an identity it puts in place, `REF S e = row[i]; c (e)`, is one element
  under `pa68run --opt` too, and a call in a routine that it puts in place lends as the routine's text says. The
  verifier holds the shape the reference engine reads (a mark stands before its call, behind it only marks and
  the hole `blocking begin`, which it asks by name; a mark behind the call, over the hole `blocking end`). The instruction itself leaves no value and has no place in a frame;
* a real result is taken as it comes, of every format: an infinity or a NaN is not a failure of the call (the
  next operation on it is checked as any other), and it goes back to a C function with its bits;
* the effects of §5.1 hold through the mode: the routine of an unmarked hole is an unqualified `PROC`, so a call
  inside a deterministic body or a pure routine text is refused (`E-CAP-1`, `E-EFF-4`), and an unmarked hole
  required as `PURE PROC` is `E-FFI-4`;
* an unmarked hole onto C that stands inside a deterministic body or a pure routine text is refused where it
  stands (`E-EFF-4`): a routine declared inside such a text may be called there because its own text is checked
  with it, and a hole has no text;
* the marks: `PURE` (slice F6a) and `BLOCKING` (slice F6b, its first part) are there, below; both together are
  `E-FFI-6`. An intrinsic (`NEST PA68`) outside the units of the standard
  environment is `E-FFI-8`; an unknown intrinsic name inside them is still a failure when it is reached, not
  `E-FFI-7`;
* diagnostics: `E-FFI-1`, `E-FFI-2`, `E-FFI-4`, `E-FFI-5`, `E-FFI-6`, `E-FFI-7` (the language indicant), `E-FFI-8`,
  `E-FFI-9`, `E-FFI-10`, `E-FFI-11`, `E-FFI-12`, and of the syntax `E-SYN-51` (a mark given twice: §2.1 has one).

**The mark `PURE` (slice F6a, §5.2).** `PURE PROC (REAL) REAL c_floor = NEST PURE C "floor"`: a hole of the
language C that is marked `PURE`, in a position that requires a `PURE PROC` mode, yields a pure routine. Elsewhere
the mark is `E-FFI-5`: where an unqualified routine or an object is required, and on an intrinsic. The compiler
checks nothing about the function, it takes the programmer's word: the routine is called in the iterations of a
`DPAR FOR`, in the units of a `DPAR`, in an `ASYNC` clause and in pure routine texts, it is handed on as any pure
routine, and the hole itself may stand inside a deterministic body or a pure routine text. Parameters and result
have C types as for every hole, names and rows are lent for the call as ever. The tasks of a program call the
function side by side, on as many threads as there are workers: a function that keeps something between calls (a
buffer of its own, a generator's state, a result left in `errno`) is not what the mark says, and nothing tells
the program. On every engine the call is what it was, the instruction `foreign`: a barrier for the optimiser,
which moves nothing across it and makes one call of two with equal arguments nowhere. The contract is not
recorded in a module's interface yet (§5.2; a module's interface description is no file).

**The mark `BLOCKING` (slice F6b, first part; §5.3).** `PROC (INT32, REF [] BITS8) INT c_read = NEST BLOCKING C
"read"`: a hole of the language C that is marked `BLOCKING` and required as a routine says that the function may
wait. On an intrinsic or an object the mark is `E-FFI-12`; where a pure routine is required the hole is `E-FFI-4`,
and inside a deterministic body or a pure routine text it is refused as every hole without `PURE` (`E-EFF-4`). So
only the user task calls such a routine: on the program's first thread, or, where it is a constituent of a parallel
clause beside others, on a helper thread (the next paragraph). A row value that is not fresh for the call (§3.2) is
copied before the call's bracket opens and given back behind it (§3.2, X153): inside the bracket only the call
stands. For the call the first thread is no active
worker of the pool: what it holds is published to the collector as at a wait in the pool, a collection that
another worker starts does not wait for the function to return, and coming back the thread waits out a collection
that runs. What is lent to the function stays where it is (the collector moves nothing) and alive (the frame that
holds it is scanned). The other workers go on with the tasks that are queued, the first thread's too. With one
worker a future that is pending waits for its `AWAIT`, as it does behind any computation of the user task: time is
lost and no outcome, since a future has no effect that the call could wait for. The reference engine has one
thread and a program compiled through C never collects: for them this part of the mark changes nothing. Between the function's
return and the thread's coming back the compiled code stores the result and makes the truth values in what was
lent 0 or 1: plain bytes of storage the thread holds, written while a collection may run; nothing is allocated
there and no reference is written.

**A constituent inside such a call (slice F6b, second part; §5.3).** The constituents of a parallel clause take
turns in one thread. A constituent that calls a function marked `BLOCKING` while other constituents exist does not
hold them: the call is made on a helper thread, and the others go on. One of them may write into a pipe what the
first one's `read` waits for, or lift the semaphore that only the caller will raise again. Where no constituent can
run and a call is out, the program waits for a function to return; the deadlock of Foundation §4.3 is found when
no constituent can run and no call is out. The constituent goes on in the program's own thread, when its function
has returned and the clause's order comes to it. A function without the mark is called in place, always.

A constituent is not ended while its function has not returned. A jump out of the clause that leaves a constituent
inside such a call is done when the function has returned: what was lent to the function may be a variable or a
row of an activation that the jump leaves, the function writes there when it returns, and nothing can keep a frame
after its routine. What the function wrote stands, its result is dropped, the constituent does not go on. A
function that never returns holds the jump for ever (before this slice it held the whole clause from its call on).
A failure ends the program at once, and so does `stop`: the process goes with the function in it. In a session
the input that follows a failed one is taken when the functions that one left have returned.

On every engine. The compiled ones let the helper run the constituent's own stack between the two ends of the
call (nothing there touches the state of a thread, which `tests/tools/waits-check.py` reads from the text). The
reference engine starts the call on a thread with the call's storage and takes its results when the function has
returned; while the function is out, the storage lent to it and the C objects are exchanged with C at every call
of any C function, each scalar judged against what it held at the last exchange: what another constituent
assigns to a name that was lent reaches the function there (in a compiled program a name is an address, and the
function sees the assignment at once), and what the function did not write is not written back. The thread of
such a call has the stack of a constituent (256 MiB); its end is `F-resource-exhaustion`. Which thread calls a
function that carries the mark is not the program's to rely on (the program's own where the call is made outside
every parallel clause).

**The wait for the standard input (slice F6b, third part).** A compiled program that reads the standard input waits
as inside a call that may wait: a collection that another worker needs does not wait for the input, and the other
constituents of a parallel clause go on. A jump that leaves a constituent which waits for input is done when the
input has come or has ended.

Not yet: the runtime's other waits are as an unmarked call still. While a session waits for its next input, and on
the reference engine at every read, a collection that another worker needs waits with the read, and so do the other
constituents of a parallel clause (on the compiled engines a read of any descriptor that would wait is such a wait
since X151). While a jump waits for the functions it leaves, the
constituents that it does not leave do not run. And a jump waits also where nothing of what it leaves was lent.

**Output and C functions.** What a program has written through its own transput comes before what a C function writes
to the same descriptor itself, and is there when a C function waits for an answer to it: the finished lines that
the runtime of a compiled program holds back (output into a file or a pipe is written in blocks, `doc/transput.md`)
are written out before every call of a C function. A line that is not finished stays the program's, as before: a
function that writes to the standard output while the program's line is open comes before that line.

**Libraries (slice F2; X235).** `PR link "name" PR` (§7) in any unit of a program, a module found by its name included.
The compiler names the libraries in the first lines of its output, and writes into its text a table that names every
C symbol of the program's holes, also of a hole in a routine that nothing calls (for which the emitters write no body);
the drivers `pa68nc` and `pa68cc` link the program with them through the helper `pa68link` (`tools/pa68link.in`,
beside the tools), every library as needed whatever the program's own code needs of it, in the order named, with
their `-L` directories. Where the program has holes or libraries, that link asks the engines' question below first:
the table of the holes' symbols (read from the objects, the runtime's names left out) linked as the engines' object
is, and what that link refuses the program is refused, so a symbol that only a program's own link defines (the
linker's `__executable_start`, the C start files' `_start`) is no symbol of the program on any engine
(`tests/ffi/libs/program_symbols.a68`); the run wrappers `pa68nrun` and `pa68crun` let the program find a shared
library of a `-L` directory when it runs, and write no run path into anything they keep. The reference engine and the
interactive engine ask the same helper before anything that names a library or a hole runs (the program, an input,
or, in a session, the units of the standard environment, the modules given and those found for them, before the first
prompt; X234): it links a small shared object whose table names the program's C symbols, with the same libraries,
directories and order, no symbol left undefined (`-z defs`, and the libraries' own needs). The engine then loads that
object as the loader itself loads a program: under a root, a shared object of names alone that `rt/c/pa68ffi.c` writes
(`root_write`), whose dependencies are the preloaded objects (`LD_PRELOAD`, `/etc/ld.so.preload`), the holes' object and
that object's own dependencies in their order (the libraries in the order named), then libm, the compiler's runtime and the
C library whatever the holes need of them, as a linked program's list has them; the libraries' dependencies follow
breadth first (`libm_dependency.a68`). The load binds deeply (`RTLD_DEEPBIND`), so every object of it looks a
name up in the root's list before it looks in the process, where the engine's executable and its C library come first:
the table of the holes, the libraries' calls of one another, of the C library and of themselves, their objects and
their constructors are bound as in a linked program, whose list is the same behind its own executable
(`tests/ffi/libs/own_calls.a68`, `one_another.a68`, `first_named.a68`, `own_preloaded.a68`).

Data of the process stay the process's: the root defines them, as absolute symbols, before anything else in the list
does. They are the data of the C library that the engine's executable has a copy of (a copy relocation: `environ`, `stdout`,
`stderr`), under every name the C library has for them. The C library itself uses the copies, and a library bound past them
would read `environ` in a place nobody writes (`environment.a68`). A name that a library of the program defines itself is
left to that library (`own_environ.a68`).

The allocator is the process's as well: the C library has allocated there before a program's library comes, and what its
`strdup` or `getline` hands out is freed by the libraries. So where a library of the program defines a name of the
allocator's family (`malloc`, `free`, `realloc` and the others the C library lets a program replace), the root defines it as
the process's; and where a library defines `malloc`, all its functions of the C library's names (`allocator.a68`,
`allocator_parts.a68`, `allocator_self.a68`). A hole onto such a name is the library's. What the libraries define is read
from their files before the load, because their constructors run in it.

What stays different under an engine that loads: a library's allocator serves the holes alone, so its blocks and the C
library's can meet and end a program that runs when it is linked (preloaded, the library serves the engine too); a C
function that a library defines anew (`write`, `strlen`) serves the runtime of a linked program too, never the engine's; a
library that loads others itself (`dlopen`) has them look in the process first; `dlsym` with `RTLD_DEFAULT` inside a library bound to itself finds an earlier
library's name first, because a deep binding takes no notice of `DT_SYMBOLIC`; a library's own `_start`, `_end`, `_edata`,
`__bss_start`, `data_start` or `_IO_stdin_used` is the program's in a linked program, as in C; and an archive's member that
defines a name of the form a native program's routines have (`pa_r17`) is refused by the native link alone. The runtime of a
sanitizer ends the process at a deep binding: where one is there (`__sanitizer_print_stack_trace`), the object is
loaded without the root, the holes are bound by the same list (`as_linked`), and the libraries' own calls look in the
process first (`tests/ffi/libs/no_deep.a68`).

The libraries see nothing of PA/68. An engine that loads exports the names of the runtime alone, to which the objects of
the interactive engine are bound (a dynamic list made from `rt/c/pa68ffinames.h`); a program linked with libraries
exports none of its names to them (its routines, `main`, the runtime's: a version script and `--exclude-libs` of
`pa68link`; a library's own function of such a name was called in the program's place, or the program's in its); and the
runtime's archive has none of the functions of libm that the language of the system layer brings
(`rt/sys/own_names.sh`), which a compiled program's holes onto `floor` or `cbrt` were once bound to.
`tests/tools/exports-check.py` reads the symbol tables for all three.

The object's own table has names with a dot
(`pa68.holes.count`), which no C library can define.
So a symbol two libraries define is the first one's, a script for the linker and an archive are read as the linker
reads them, the code called is the code the linker chose, and a version is the one the linker binds (the default).
The interactive engine's objects call the holes' C functions through stubs of their own that jump to those addresses
(`rt/c/pa68jit.c`; a stub's name has a dot, `pa68.hole.NAME`, and the object's calls are renamed to it, so no stub can
meet a library's definition); a C object of a hole likewise, by an absolute symbol of the table's address that the
object leaves to the loader (a dynamic list; the linker binding it in the object would add the load's bias). In a
session every input that adds a hole or a library makes a new object, linked with the objects made before it (through the
descriptors kept of them, which no program the engine starts but the helper is given: they are closed on its other
children's start), so an archive's member an earlier input linked is not linked again: its constructors run once.
Every object binds its own definitions in it as an executable binds them (`-Bsymbolic`: a member compiled as the C
compiler compiles by default, `-fPIE`), and every link finds a library's own dependencies in the `-L` directories
(`-rpath-link`; the engines' object has them as its run path, the run wrappers as `LD_LIBRARY_PATH`). A library with a
run path of its own (`DT_RUNPATH`) takes no other object's run path for its dependencies: where the run wrappers'
`LD_LIBRARY_PATH` finds such a dependency in an `-L` directory (the first that holds its name), the engines' object
names it itself, behind its own libraries and the C library, in the loader's breadth-first order (the loader's list
mode on the object alone tells it), so the engines take the copy and keep the order the linked program has; a
dependency found elsewhere is found there by the engines too, and one found nowhere is the load's refusal as before
(X235's third review, F7). The names PA/68's runtime exports (`rt/c/pa68ffinames.h`, generated from the runtime by
`rt/c/gen_ffinames.py`, `make ffinames`, held by check-generated) go to no linker: a compiled program is linked with
the runtime, the reference interpreter has none of its own, and the compiler's texts it runs name some (HOSTTEXT's
PA/68 variant, the JIT's unit); it looks them up in its own executable when the hole is called, never in a library
(where it has none, the call is a failure of class `implementation`, as on the interpreter PA/68 builds, which exports
none; the list counts the runtime's weak and common exports too). A name
is the runtime's because the runtime exports it: a library's function that begins as the runtime's names do goes to
the linker as any other (`tests/ffi/libs/user_prefixed.a68`). What the linker refuses, `pa68link` tells in one set of
lines for every engine, the tool's name before them, the status of a refused program (3): `the library PATH needs NAME, a
name of PA/68's runtime, which foreign code cannot use` (the member's line likewise), `the member MEMBER of the library
PATH is no position-independent code, which the engines that load a program's libraries cannot load: compile it with
-fPIC`, `the C symbol NAME is only in a library that a library of the program needs, which the link does not search for
the program's own needs (name that library in a link pragmat)` (what a member or an object needs; a hole's such
symbol has the hole's line below), `the linker ran out of file descriptors (the limit of open files, ulimit -n, is too
low for the link)`, `the library NAME of a link
pragmat is not found (libNAME.so, in the -L directories or those of the system)` (without "of a link pragmat" for a
library given with `-lNAME` to `pa68nc` or `pa68cc`), `the library PATH needs C symbols that no library of the program
has (name the library that has them in a link pragmat)`, `the C symbol NAME of a formal hole is in no library of the
program (the libraries of its link pragmats and those of the engine)` (a symbol that only a library's own dependency
defines among them, each once, in the order of their names), `the C object NAME of a formal hole is a thread-local
object, which a hole cannot name (it has no single address)`, and where the C compiler is not there (an installation
without one: only programs with holes or link pragmats need it) `the C compiler cc is not there: ...`; `the member
MEMBER of the library PATH needs C symbols that no library of the program has (...)` for a member of an archive, `the
object PATH needs ...` for an object given to the link, `the C symbol NAME of a formal hole is defined by the object
PATH given to the link, which the engines that load a program's libraries cannot see (put the object into a library,
and name the library in a link pragmat)`, `no directory can be made for the link ... (REASON)` where `TMPDIR` cannot be
written, `the list of the runtime's names FILE is not there` or `is not the one of the runtime beside it`
(`pa68ffinames.txt` beside the runtime, whose first line names the runtime it was made for); anything else in the
linker's own words, which it speaks under `LC_ALL=C` (`tests/tools/libs-check.py`). The helper is waited for also
where the program has set `SIGCHLD` to be ignored. Where a library is not found or a symbol is missing, nothing
is loaded and no constructor runs, so in a session an input refused so leaves nothing behind: a later input that
calls a function of a library named beside the missing one without naming it is refused as one that names no
library. The cost: one link of a small object, about 8 ms (31 ms for 4000 holes), for a run that has holes or link
pragmats, for an input of a session that adds any, and beside the link of such a compiled program (none of the
compilation's time measured on the clock; of the processor about 12 ms for one hole and 31 ms for 4000, three and six
per cent of a native compilation of such a program, one and two through C); the interactive engine reads its own
object's relocations and renames its calls and C objects for the stubs besides (about 11 ms each for the 3.9 MB object
of a whole program under `pa68jrun`, whose run with holes takes 1.11 s for main's 1.05). A compiled program pays at every start a
dynamic relocation for every hole, called or not, whose table stays in the executable: about 50 to 75 ns a hole
(0.6 ms more at a start for 8000 holes, 1.5 ms for 32000; 1000 holes stay within the spread of a start of 0.9 ms;
ROADMAP: the holes' names as facts of the object instead). The interface description of a module is not a file yet (a
program is compiled with the units it accesses), so nothing is recorded there.

The compiler is its own first client: the reference engine reaches its generic caller through `NEST C` holes
(`src/sysio/foreigncalls.a68`, one text for GNU Algol 68's mapping at stage 0 and this document's from stage 1 on,
over the platform modes `TINT` and `TREAL`).

**Texts.** A C function takes a text as bytes with a zero behind them and gives one back as a pointer into its own
memory. The library module `CTEXTS` (`rt/lib/ctexts.a68`, `doc/libraries.md`) has both ways: `c_string (s)[1]` is
the pointer for a `REF BITS8` parameter, `text_at (p)` the text at a handle. The conversions between a text and
UTF-8 (`utf8 of`, `string of utf8` in §6) are PA/68 text of the module `ENCODINGS`, `utf8_of` and `text_of_utf8`,
not intrinsics.

**C objects (slice F5).** A hole onto C whose required mode is no routine's is an object (§2.1): `INT32 n = NEST C
"optind"` is its value when the hole is elaborated, `REF INT32 p = NEST C "&optind"` its name, of the primal scope,
through which the program reads and writes the object itself; the mode is a scalar or a structure of §3.1,
`FOREIGN` for a pointer. A hole as the body of a routine text (`PROC now = INT32: NEST C "optind"`) reads at every
call. The compiled engines address the object as the linker resolves it (the C backend through a declaration
of its own with an assembler label, the native backend through the global offset table, in a session too). The
reference engine keeps a cell for an object, one for an address, so that two names of one object are one name;
C code runs only inside the call of a C function, so before a call every scalar that the program has changed in
an object it has taken is written to it, and after the call every one is read back. (What the program has not
changed is not written: an object may be a constant of its library, in storage that cannot be written. What it
writes it writes encoded, scalar by scalar, so it does not write the bytes of a structure that are no value; the
compiled engines store the bytes of the value as they are. Behind an assignation by the object's identifier or a
selection from it (§2.1) the lowering writes the instruction `c-clean` with the object's whole name where its mode has
such bytes: the compiled engines call `pa_x_c_pad_object`, which looks at those bytes and writes zeros where they are not
zero, and the reference engine does the same in C's storage itself, byte by byte, never a scalar, so what a function
running beside the program (§5.3) has changed stays (X153). Until
2026-11-17 every scalar was written, and the first call behind a constant ended the interpreter.) A name of an object, or of a field of one,
given to a C function is the object's own address on every engine. One object taken with two modes is two ways
of reading one storage in a compiled program and a failure of class `implementation` in the reference engine.
An object hole inside a deterministic body or a pure routine text is refused like every hole onto C (`E-EFF-4`).

**Routines as parameters (X215, §4.4 as revised).** A routine given to a C function is a trampoline for the call on every
engine: a stub of pages the runtime makes (written while not executable, then executable and never written again;
`rt/c/pa68ffi.c`), whose slot leads to an adapter the compiler writes for the signature (natively in assembly; through C
a C function reached through a bridge that puts the record into a thread-local) or, in the reference engine, to one
generic entry that lays the arguments out as C gave them and comes into the interpreter through the entry the
interpreter hands with each call it makes. The routine runs on the calling task on the calling thread: the main
thread (the user task, a constituent; inside a call marked `BLOCKING` made in place the thread rejoins the pool's count
for the callback), a worker (a pure routine of a task). The pending outcomes are held as §4.4 says on every engine, the
program's failure and a stop included, also outside a session. The reference engine runs a callback as a nested run of
the calling task; it exchanges the storage lent to the calls that are out with C at a callback's entry and exit, so
that the routine reads a row that qsort sorts as qsort has it. Durable trampolines (X215c): `callback` makes a record
that lives until `release callback` ends it, with the witness of its routine's environ as an event routine has it
(D74; asked at every call through it) and whether the routine is pure; `release callback` asks whether the handle is a
stub of the runtime's pages (any bits may reach it) and its record a durable one that lives. Other threads (X215d): a
callback that a thread the runtime does not know calls is a request in a queue (`rt/c/pa68ffi.c`), on which that thread
waits; the compiled engines run it as a fresh fiber of the main thread (the adapter's inner part, with the adapter's
frame on the waiting thread's stack) at a poll of the user task or a constituent, where it waits (a `DOWN`, the idle
context, a join, an `AWAIT`), and the reference engine as a fresh task every 4096 steps of the user task and where it
waits. A call marked `BLOCKING` that the user task makes while a trampoline lives goes to a thread of its own, so that
the main thread serves meanwhile. A callback on the thread of a constituent's call marked `BLOCKING` (or the user
task's, so made) runs in the task that made the call: the compiled engines bring the fiber home from its helper for the
callback and give it back to the same helper behind it (the function goes on on the thread it began on), the reference
engine runs it as a nested run of that task; an outcome that waits does so in the call's record. While a durable
trampoline lives, a program whose tasks are all halted waits for a callback (D120). A constituent that a sibling's jump
ends while it is inside a callback runs again with its end pending: it lands at its callbacks' boundaries, its C
functions return, it ends, and the jump goes on. A fiber's outcome that waits is part of its context (the fibers of the
main thread take turns). In the reference engine a callback that halts at a `DOWN`, or starts a call that may wait,
inside a constituent fails (`F-implementation`): the engine cannot leave the C function meanwhile; nor does it end a
constituent halted inside a callback by a sibling's jump, for none can halt there. The repairs of the two reviews
(2026-12-14): the compiled adapters give C every callee-saved register back, `r15` too, also behind an outcome that
lands; a fiber's record of its innermost boundary is right at every moment; a routine is called by its call's own task
alone (a stub knows the task, fiber and worker of its call); tasks made inside a callback carry a mark that stops a
cancellation from outside at the callback, and a task inside a callback of its own call is no stop for its children; the
reference engine gives a name C gives into storage it mirrors the cell it has for that storage, as a value that carries
the callback's scope beside it (`ForeignName`), and has a ring of stubs of its own beside the compiled runtime's (the
interpreter PA/68 builds has both). A stub that ends keeps naming its record until it is given out again, and a request
of another thread holds the record it names (`holds`): the records kept after their end go back in the order they ended,
a held one behind the others again; the reference engine's entries follow the foreign layer's ring. Where requests wait,
the user task's polls owe a look (`cb_due`, set and cleared under the pool's lock on both sides) only while the main
thread can serve; a world of one thread collects only where a collection is due. In the reference engine a jump to
`fin` or a stop that revokes from a constituent of a parallel clause inside a callback is `F-implementation` (it cannot
hold it there; the compiled engines hold it), as are a callback of another thread that halts at a `DOWN` and a call
that may wait made inside a constituent's callback; its reads of the standard input are no waits for callbacks (as they
hold the other constituents, the roadmap's line on reads in `PAR`): a program whose read waits for a callback of
another thread waits for ever there. In a session the interpreting engine's failure at a `DOWN` inside a callback is
told where the compiled session tells the input's own failure: the two transcripts differ in that line alone
(`tests/ffi/sessions/callbacks_left_inside.in`). A callback costs a comparison of qsort 6.4 ns natively and 5.2 ns through C
beyond the routine's own work (`tests/tools/cbcost-check.py`). (X229) A thread of a C library takes nothing of the
program's collector, so its end leaves nothing behind; foreign code that calls the collector's own entries on a thread
of its own is refused where workers exist (`F-implementation`, status 70): such a thread takes part in no collection
(`doc/native/collector.md`, "The threads of the collector").

**Not implemented yet** (the order of work is in the ROADMAP): variadic C functions have no mapping at all (a hole's mode
fixes the number of parameters).
