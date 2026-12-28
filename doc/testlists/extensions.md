# The test lists of the extensions' words, modes and clauses

Which tests hold what section 10.3 of `spec/foundation_specification.md` asks for the words, the modes and the clauses of
the deterministic extensions. The other lists, and how the tables are read, are in
[The Foundation's test lists](../testlists.md#how-to-read-the-tables).

## The reserved words of the extensions

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| N1 | "a program that declares them as mode indications, operators and priorities, accepted in the Report profile and rejected with `E-SYN-53` in the extended profile": each of the seven words | `tests/run/report_words.a68`, `tests/run/report_profile.a68`, `tests/run/fail_reserved_words.a68`, `tests/run/fail_vec_reserved.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| N2 | "and a module that declares one of them and publishes it, rejected with `E-SYN-53` in its own text both where it is compiled for itself and where it is compiled with a program that accesses it" | `tests/mod/fail_reserved_applied.a68`, `tests/mod/fail_reserved_unapplied.a68` | `check-lib`, `check-opt` | ref aot jit opt |
| N3 | "whether or not any text applies the word": found by a program that applies it, and by one that applies none of the seven | `tests/mod/fail_reserved_applied.a68`, `tests/mod/fail_reserved_unapplied.a68` | `check-lib`, `check-opt` | ref aot jit opt |

`check-sep` runs the rest, `tests/sep/reserved_words`: the module compiled for itself, and an interface made before a
word was reserved.

## The declarers of the qualified modes

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| Q1 | "`FUT [] INT` accepted in an identity declaration, as a formal parameter, in a cast, after `REF`, in a generator, in a variable declaration and in a mode declaration" | `tests/run/fut_declarers.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q2 | "in each of those positions `FUT` followed by a declarer with bounds and by one with `FLEX`, directly and inside a structure, each rejected with `E-SYN-55`" | `tests/run/fail_fut_declarers.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q3 | "a mode indication whose declaration has bounds with an observable effect, after `FUT`, which is accepted and whose bounds are not elaborated on that account" | `tests/run/formal_deflex.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q4 | "`FUT STRING` and `FUT [] CHAR` used as one mode in an identity declaration, in a call and in operator identification": also in nested ranges | `tests/run/formal_deflex.a68`, `tests/run/formal_spellings.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q5 | "a recursive mode with a flexible field and a `FUT` of itself" | `tests/run/formal_deflex.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q6 | "for `PURE PROC`, parameter and result declarers with bounds or `FLEX`, diagnosed as in the unqualified `PROC` also where the `PURE PROC` follows `FUT`" | `tests/run/fail_pure_proc_declarers.a68`, `tests/run/fail_formal_flex.a68`, `tests/run/fail_declarer_bounds.a68`, `tests/run/fail_fut_declarers.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q7 | "`PURE PROC (STRING) STRING` and `PURE PROC ([] CHAR) [] CHAR` used as one mode": ascribed, relaxed, and in a conformity clause | `tests/run/formal_deflex.a68`, `tests/run/formal_spellings.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |
| Q8 | "Each code has a positive and a negative test" (§10.3.1): `E-SYN-55`, bounds or `FLEX` after `FUT`, and `FUT [] INT` in every position, taken | `tests/run/fail_fut_declarers.a68`, `tests/run/fut_declarers.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt` | ref aot jit opt |

- Q3 has an identity declaration, a variable declaration and a generator.
- Q5 runs the program. The mode itself is the golden `tests/modes/formal_deflex_modes.modes` of `check-modes`.
- Q6 gets `E-MODE-137`, and has the `PROC` form beside each line.

### In modules compiled by themselves

`check-sep` runs these beside the tests of the table:

| Row | Test |
|---|---|
| Q1 | `tests/sep/fut_formal` |
| Q2 | `tests/sep/fut_formal_refused` |
| Q4 | `tests/sep/formal_ops` |

## The clauses of the extension

### The brackets of a `DPAR`

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| Z10 | "`DPAR BEGIN u1, u2 END`, with the yield of `DPAR (u1, u2)`" | `tests/run/dpar_pack.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| Z11 | "`DPAR BEGIN u1 END`, rejected as `DPAR (u1)` is" | `tests/run/fail_dpar_pack.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |

### The clause after `ASYNC`

| Id | Item | Tests | Run by | §10.7 |
|---|---|---|---|---|
| Z12 | "after `ASYNC`, a closed clause in both styles, a conditional, a case and a conformity clause in both styles" | `tests/run/async_clauses.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| Z13 | "a row display, a structure display, a vacuum, a `DPAR` clause and a `DPAR FOR` clause, each with the outcome of the same clause enclosed in a closed clause" | `tests/run/async_clauses.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| Z14 | "a conditional clause after `ASYNC` whose enquiry applies a variable that is assigned to before the future is awaited, without effect on the outcome" | `tests/run/async_enquiry.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| Z15 | "and one whose enquiry fails, where the failure is the outcome of the future and no failure of the creating task": and a case and a conformity clause | `tests/run/fail_async_enquiry.a68`, `tests/run/fail_async_enquiry_case.a68`, `tests/run/fail_async_enquiry_united.a68`, `tests/run/async_enquiry.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |
| Z16 | "and as rejected, a loop clause and a parallel clause after `ASYNC`, and a collateral clause where the mode of the future’s value is neither a row nor a structure mode" | `tests/run/fail_async_clauses.a68` | `check-run`, `check-c`, `check-native-run`, `check-jit`, `check-opt`, `check-shipped` | ref aot jit opt |

### What the tests have beside the list

- `async_enquiry.a68` assigns to what the enquiry of a case and of a conformity clause, a display and the three bounds of a
  `DPAR FOR` apply as well.
- A unit of a display and a bound of a `DPAR FOR` that fail are the future's failure too
  (`tests/run/fail_async_display.a68`, `tests/run/fail_async_dpar_for_to.a68`).
- A choice that stands around the `ASYNC` fails in the creating task (`tests/run/fail_async_enquiry_here.a68`).
- An access clause after `ASYNC`: `tests/run/async_access.a68` and `tests/run/fail_async_access.a68`.
- `check-repl` has such futures in a session, with a later input that assigns to what they captured.
