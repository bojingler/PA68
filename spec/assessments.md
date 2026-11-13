# Assessments of three Report-undefined situations

## Companion document A, Draft 1 (2026-11-06) — input for Foundation Release 1.4

The README of 2026-11-06 asks for separate assessments of three places where the Revised
Report leaves behaviour undefined or where its model no longer fits. Each section gives the
Report's text, what PA/68 does today, the options, and a recommendation. A recommendation
becomes a decision (`plan/decisions.md`) when the user confirms it; until then the current
behaviour stands. Report references are to the Revised Report on the Algorithmic Language
ALGOL 68 (van Wijngaarden et al., 1975).

---

## A-1 The lifetime (scope) rule under the extensions

### The Report

A name, a routine or a format has a *scope*, the environ it may not outlive (RR 2.1.1.3,
2.1.2). The Report makes the rule a condition on three actions: an assignation whose source
has a scope smaller than the destination's (RR 5.2.1.2.b, "if … the scope of the value is
smaller … the further elaboration is undefined"), the ascription of a value to an identifier
or the yield of a routine (RR 4.4.2.b, 5.4.1.2), and the use of a name after its environ has
ended, which the two conditions make unreachable in a correct program. "Undefined" permits an
implementation to check, to ignore, or to do anything else; the Report does not require a
check.

### PA/68 today

Foundation §2.10 requires the scope conditions to be *enforced*: by static analysis where a
proof exists and by a dynamic check otherwise (decision D14). Both engines carry an
**environ age** on every name, routine value and future (`doc/cabi.md`, "Environ ages") and
compare ages at assignations, yields and publications (`check scope`, `check yield` in the
IR); a violation is a program failure of class `scope` (manifest §7). The check is part of
the observability check set as `scope` (O-4.1). Storage of `LOC` generators lives on a data
stack released with its environ, so an unchecked escape would be a dangling pointer: the
check is what makes the engines memory safe for Report programs.

The age is a counter, not a tree position. Foundation §2.10 item 2 asks for environ identity
and ancestry under `PAR`; the counter is nevertheless sound for the actions the Report
restricts, because a name created in one parallel constituent can reach a sibling constituent
only through a variable of a common ancestor environ, and that assignation compares the
name's age with the ancestor's, which is older than both constituents. The sibling-to-sibling
comparison that a counter gets wrong never occurs at a checked action.

### The extensions

The deterministic extensions were designed so that they add no escape:

* `ASYNC`, `DPAR` and `DPAR FOR` bodies capture only *shareable* values (Foundation §5.2,
  §5.3), and shareable modes contain no names, so no name crosses a task boundary.
* A `FUT M` holds a shareable value; it may outlive its creating environ (Foundation §5.8)
  precisely because it retains no name. `AWAIT` yields a value, never a name.
* A `PURE PROC` closes over shareable values only (Foundation §6.2), so a pure routine value
  has primal scope and can be stored anywhere.
* `SNAPSHOT` copies.

The one place where the extensions meet the scope rule is a *non-pure* routine value or a
name created inside a deterministic body and returned as the body's result: Foundation §5.5
requires the result to be shareable, so the front end rejects it (E-MODE codes), and nothing
reaches the dynamic check. The reference engine agrees with the C backend on every scope test
of the corpora.

### Options

| | Option | Consequence |
|---|---|---|
| (a) | Keep the dynamic check in every engine and every build | one integer comparison per checked action; Report-undefined programs fail deterministically with a position; memory safety of the data stack is guaranteed |
| (b) | Make the check part of the selectable set (`--check=no-scope` for release builds) | release code is faster by a comparison per name assignation; a violating program is memory unsafe instead of failing |
| (c) | Heap-allocate every local whose name may escape (escape analysis) and let the program continue | contradicts Foundation §2.11 ("allocation is not scope permission"): the Report says the program is wrong, and a silently working wrong program is not portable to other implementations |
| (d) | A static-only sublanguage (ALGOL 68S tradition) that rejects every unprovable case | rejects Report-legal programs (Foundation §2.10 item 3 forbids this for the Report profile); possible as a separate profile |

### Recommendation

Adopt (a) as the default of every engine and (b) as the release option, which is what the
check set of O-4.1 already expresses: `scope` is on by default in the reference engine and in
the compilers, `--check=no-scope` turns it off for code whose author accepts the Report's
"undefined" literally. Do not adopt (c); escape analysis may still move storage to the heap
*for safety* when the collector of Milestone C arrives (a dangling name then points to live
but semantically dead storage, which §2.11 permits), but the check still fails the program.
The extensions need no further rule: their shareability conditions are the lifetime rule in
static form, and the Foundation text of §5.8 and §6.2 should say so explicitly in Release
1.4. One wording change for Foundation §2.10 item 2: "environ identity and ancestry" is the
semantic requirement; a monotone counter satisfies it for the checked actions, and the text
should say that this is sufficient, so that an implementation is not forced to build a tree.

---

## A-2 Waiting outside a parallel clause

### The Report

`DOWN` on a semaphore whose value is zero halts the elaboration of the process (RR
10.2.4.d): "… if the value is 0, the process is halted … resumed … by an `UP` … in another
process; if the elaboration of the particular-program is not, at that time, in a parallel
clause, then the further elaboration is undefined" (paraphrased: the Report says the process
"is halted" and leaves undefined what happens when there is no other process to resume it).

### PA/68 today

Foundation §4.3 records the policy for the related situation of *every* constituent of a
parallel clause halted: a program failure of class `deadlock` naming the blocked positions
(manifest §7). Stage 0 elaborates `PAR` constituents in order, and a `DOWN` that would halt
is reported as that failure; outside a parallel clause the program has one logical task, it
is the only one that could `UP`, and the same rule applies: both engines report `deadlock`
at the position of the `DOWN`.

### What changes with the runtime

With the parallel runtime of WP R0 (fibers and workers), and with the events of D32 (timers,
signals, asynchronous transput completion), a `DOWN` outside a parallel clause may be a
legitimate wait: an event handler installed earlier can perform the `UP`. The deterministic
extensions never need it: `AWAIT` waits for a future that always completes or fails, and
deterministic bodies have no effects, so they can neither `UP` nor `DOWN`.

### Options

| | Option | Consequence |
|---|---|---|
| (a) | `DOWN` outside `PAR` on a zero semaphore is always a `deadlock` failure | simple; forbids event loops built on semaphores |
| (b) | `DOWN` outside `PAR` is a no-op or yields at once | breaks the semaphore's meaning; programs that rely on it are wrong on every other implementation |
| (c) | The general rule of Foundation §4.3: a halted task is a deadlock only when no pending source of an `UP` exists; pending sources are other runnable tasks, installed event handlers and asynchronous transput; the runtime keeps the registry | subsumes the Report's undefined case, allows event loops, needs the registry in the runtime |

### Recommendation

Adopt (c), which is the Foundation's existing text read to the letter ("no pending transput,
future or external event can unblock any of them"). The runtime of WP R0 keeps an explicit
registry of pending external sources (event installers of D32, timers, signal handlers,
asynchronous transput); `DOWN` that halts the last runnable task with an empty registry is a
`deadlock` failure at once, with a non-empty registry the task waits. Foundation Release 1.4
should move the sentence from §4.3 ("All constituents halted") to a paragraph of its own,
"Halting outside a parallel clause", and name the registry. Nothing changes for stage 0:
the registry is empty, so the current behaviour is the special case.

---

## A-3 `associate` and the Report's fixed-size books

### The Report

`PROC associate = (REF FILE file, REF [] [] [] CHAR text) VOID` (RR 10.3.1.4.e) connects a
file with a book whose text is the given row: pages, lines and characters with the bounds of
the row, fixed for the life of the association. Writing starts at the beginning of the book
(the current position is reset), and the row is overwritten in place; the book is readable,
writable and of random access (it may be reset and set), not binary and not compressible (the
Report's channel for it has `bin`, `compress` and `reidf` false); its logical end stands behind
the last page.

### PA/68 today

The prelude provides `associate = (REF FILE f, REF STRING s)`: the string is a memory book
whose lines are split at newline characters, flexible in length; writing past the end extends
the book, and the string's name is kept in the file table (`rt/prelude/transput.a68`). This
is the form Algol 68 Genie offers and the one portable programs use (a string buffer for
formatting), but it is **not** the Report's signature: a Report program that passes a
`REF [] [] [] CHAR` does not compile. `doc/transput.md` lists the gap.

### Options

| | Option | Consequence |
|---|---|---|
| (a) | The Report's signature only | conformant; useless for the common "format into a string" idiom, which needs fixed pages and lines sized in advance |
| (b) | The `REF STRING` form only (today) | the common idiom works; the Report's programs do not compile |
| (c) | One `associate` whose second parameter is `UNION (REF [] [] [] CHAR, REF [] [] CHAR, REF [] CHAR, REF STRING)`: the Report's form with the Report's fixed-size semantics, a one-page form (lines fixed, characters fixed), a one-line form, and the string form with flexible growth | a call with the Report's actual parameter is strong, so the uniting coercion makes every Report program compile unchanged; the string form keeps today's behaviour; the three fixed forms share one implementation (a memory book with fixed bounds) |

### Recommendation

Adopt (c). The fixed forms follow the Report: the book has the row's bounds, `reset` rewinds,
writing overwrites in place, writing beyond a line's or page's end is a `line end` or `page
end` event and beyond the book a `physical file end` event; `set` positions within the bounds.
The `REF STRING` form is the PA/68 extension: one page, lines split at newline characters,
flexible: writing beyond the end grows the string, and the string receives the text when the
file is closed and at every `newline` (so a partially written buffer is visible). The scope
of the row's or string's name is the program's responsibility, as today (the file table counts
it primal). This belongs to WP R3 (transput completion); it is a conformance fix, not a
behaviour change for existing PA/68 programs.

**Decided on 2026-11-13 (decision D64): (c) is adopted as recommended.** Implemented in the
prelude (`rt/prelude/transput.a68`; `doc/transput.md` has the section): a fourth kind of book
whose text is the associated rows, a name of a page or of a line taken as the Report's rowing
has it; the string's book hands its text over at every `newline` and `newpage` that is written
and at `close`, and keeps its pages (form feeds), which the recommendation's "one page" did not
foresee. The Report's own example with an associated row of 80 characters (program appl18 of
the MC Test Set) runs on every engine.
