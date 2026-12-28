# Refused syntax and modes, case by case

The codes of [the tables](../diagnostics.md) whose condition has several cases, with an example and what to write
instead.

## Characters

### `E-LEX-100`

| What is refused | Where |
|---|---|
| a character that begins no symbol; the message gives its code point | outside comments and denotations |
| a point that begins no denotation | the same |
| a malformed UTF-8 sequence, or the replacement character U+FFFD | everywhere, also in comments, pragmats, strings, format texts and the prose of a Markdown source |

A run of malformed sequences is told once.

## Clauses

### `E-SYN-10`

A choice clause written in words has the words of its own kind (RR 9.1.1.a to e).

| Clause | Its words |
|---|---|
| conditional | `IF`, `THEN`, `ELIF`, `ELSE`, `FI` |
| case, conformity | `CASE`, `IN`, `OUSE`, `OUT`, `ESAC` |

```algol68 refused E-SYN-10
BEGIN
  INT k = 3;
  print ((CASE k IN "one", "two" ELSE "many" ESAC, newline))
END
```

- A wrong `ELIF`, `ELSE`, `OUSE` or `OUT` is told with the word that is due, and the clause is read on as meant.
- A clause of the other kind stands in the out part with its own words: `CASE k IN a, b OUT IF c THEN d ELSE e FI ESAC`.
- Where a clause does not end in its own `FI` or `ESAC`, the brackets are told instead (`E-SYN-3`).
- The brief forms have the same signs for every kind: `(k | a, b | c)`, `(c | a |: d | b | e)`.

### `E-SYN-41`

A clause has a unit where one belongs, and a completer (`EXIT`) stands between a unit and a label (RR 3.2.1.b).

```algol68 refused E-SYN-41
BEGIN
  INT n = 3;
  IF n > 2 THEN FI;
  print ((n, newline))
END
```

Write `SKIP`, the unit that does nothing:

```algol68 program
BEGIN
  INT n = 3;
  IF n > 2 THEN SKIP FI;
  print ((whole (n, 0), newline))
END
```
```output
3
```

Refused are

- an empty clause, and nothing behind a comma, a label or `EXIT`;
- a unit or a declaration behind `EXIT` without a label;
- a declaration in front of `EXIT`, told at the `EXIT`;
- a semicolon or a comma behind `EXIT`, a label or a separator, told at what stands before it. That holds at the end of
  a session's input too;
- `EXIT`, a label or a comma at the end of a program without `BEGIN` and `END`.

Directly in a module's prelude or postlude a completer is `E-SYN-54`.

### `E-SYN-54`

The prelude and the postlude of a module are declarations and units separated by semicolons, and no series of the
Report. So they have no labels and no `EXIT`.

A clause or a routine text inside either keeps its own labels and completers. So does an input of a session, although it
is the prelude of a module of its own.

```algol68 refused E-SYN-54
BEGIN
  MODULE M = DEF
    INT n := 0;
    again: n +:= 1;
    IF n < 3 THEN again FI
  FED;
  ACCESS M (SKIP)
END
```

Put the labels into a clause of their own: `BEGIN again: n +:= 1; IF n < 3 THEN again FI END`.

### `E-SYN-56`

The out part of a choice clause, behind `OUT` or `ELSE`, is a serial clause (RR 3.4.1.l). A further specified unit
stands behind a comma in the in part, or behind `|:` and an enquiry.

```algol68 refused E-SYN-56
BEGIN
  UNION (INT, REAL) u := 2;
  print ((whole ((u | (REAL r): ROUND r | (INT i): i), 0), newline))
END
```
```algol68 program
BEGIN
  UNION (INT, REAL) u := 2;
  print ((whole ((u | (REAL r): ROUND r, (INT i): i), 0), newline))
END
```
```output
2
```

### `E-SYN-62`

The in part of a `CASE` over an integer is two units or more, separated by commas (RR 3.4.1.g). That of a conformity
clause is a list of specified units.

```algol68 refused E-SYN-62
BEGIN
  INT k = 1;
  CASE k IN print ("one"); print (newline) OUT SKIP ESAC
END
```

| What is refused | What to do |
|---|---|
| a series: a semicolon, a declaration, a label, `EXIT` | enclose it: `(print ("one"); print (newline))` |
| a single unit; `--gnu` takes it | write an `IF`, or `SKIP` as the second |
| a semicolon behind a specified unit | write a comma |

It holds behind `OUSE` too. The brief form is `E-MODE-143`.

### `E-SYN-63`

An enquiry has no labels, so nothing jumps back into it (RR 3.4.1.c, 3.5.1.g). Enquiries stand behind `IF`, `ELIF`,
`CASE`, `OUSE`, the opening parenthesis of a brief clause and `|:`, and behind `WHILE`; also in the unit of a format.

```algol68 refused E-SYN-63
BEGIN
  INT n := 0;
  IF again: n +:= 1; n < 3 THEN again FI
END
```

- It is told once a series, at the first label.
- A clause that is enclosed in the enquiry keeps its labels.
- Where the enquiry did not end at its own `THEN`, `IN`, `DO` or bar, the missing symbol is told instead (`E-SYN-10`).
  Nor is it told where the parser refused something else in the enquiry, other than `E-SYN-35`.

### `E-SYN-100`

The units of a series have semicolons between them (RR 3.2.1.b). A series is every enquiry, both parts of a conditional
clause, every out part, and the `WHILE` and the `DO` part of a loop.

So is a program without `BEGIN` and `END`.

```algol68 refused E-SYN-100
BEGIN
  INT k := 3;
  IF k > 1, k < 9 THEN print ("in"), print (newline) FI
END
```

| What was meant | What to write |
|---|---|
| one after the other | a semicolon: `print ("in"); print (newline)` |
| both conditions | an operator: `k > 1 AND k < 9` |
| a display | parentheses: `IF b THEN (6, 5) ELSE (7, 8) FI` |
| a choice clause beside another unit | parentheses: `((b \| 5 \| 6), 2)` |

- It is told once a part, at its last comma, where the part ended at its own symbol.
- In a brief clause over a truth value it is told of the part behind the first bar too. Over an integer that is the in
  part of a case clause, which has commas.
- Commas together with a semicolon, a declaration or a label are `E-SYN-34`. In the prelude or the postlude of a module
  commas are `E-MOD-6`.

## Declarations

### `E-SYN-53`

The reserved words of the extensions are `DPAR`, `ASYNC`, `AWAIT`, `SNAPSHOT`, `FUT`, `PURE` and `VEC`. A program of the
Report that declares one of them is read with [`--report`](../options.md).

The declaration behind the word is read on.

### `E-SYN-55`

The declarer after `FUT` is formal in every context. So it has no bounds and no `FLEX`, neither itself nor in a field of
a structure or the element of a row.

```algol68 refused E-SYN-55
BEGIN
  FUT [1 : 3] INT f = ASYNC ((1, 2, 3));
  print (((AWAIT f)[2], newline))
END
```

Write `FUT [] INT`. What a `REF`, `PROC`, `PURE PROC` or `UNION` inside may have is `E-MODE-137`.

### `E-SYN-58`

`PR main stack SIZE PR` and `PR task stack SIZE PR` take [a size](../options/pragmats.md#the-size) from 64K to 1T.

### `E-SYN-59`

`PURE PROC f = ...` is the short form of an identity declaration. A variable has the qualified mode in its declarer:

```algol68 refused E-SYN-59
BEGIN
  PURE PROC f := (INT n) INT: n + 1;
  print ((whole (f (1), 0), newline))
END
```
```algol68 program
BEGIN
  PURE PROC (INT) INT f := (INT n) INT: n + 1;
  print ((whole (f (1), 0), newline))
END
```
```output
2
```

A generator before the short form is refused too: `LOC PURE PROC f ...`.

### `E-SYN-60`

An identity declaration has a formal declarer and no generator (RR 4.4.1.a, c).

```algol68 refused E-SYN-60
BEGIN
  LOC INT x = 3;
  print ((whole (x, 0), newline))
END
```

Write `INT x = 3` for a value or `LOC INT x := 3` for a variable.

- It holds for `LOC`, `HEAP` and `VEC`, and is told at the generator, once a declaration.
- Behind another syntax error of the same declaration it is not told.
- Behind `PURE PROC` it is `E-SYN-59`.

### `E-SYN-61`

PA/68 has `LONG LONG` at most, and `SHORT SHORT SHORT`; for `BYTES`, `SHORT SHORT`. The sizes are those of the target.

With `--fold-sizes` a tool reads a size beyond them as the longest or the shortest.

## Modes

### `E-MODE-3`

Nothing coerces into `PURE PROC`. So a `PURE PROC` parameter takes

- a routine that is pure already;
- a routine text that is written there. It becomes a pure one, and is checked as one;
- the name of a standard routine that a pure routine may call ([below](#standard-routines)).

The text may stand in parentheses, in a cast, before or behind `EXIT`, or in a part of a choice.

In a choice that is an operand, a text becomes pure where another part is pure already and no operator takes the text as
it is.

The source of `PURE PROC m = ...` is a routine text, or a routine that is pure already. `PURE` does not make another
routine pure.

#### Standard routines

The name of a routine that a pure routine may call ([purity.md](../purity.md)) is taken where the mode required has
exactly the routine's own parameters and result.

```algol68 program
BEGIN
  PURE PROC at_two = (PURE PROC (REAL) REAL f) REAL: f (2.0);
  print ((fixed (at_two (sqrt), 0, 3), " ", fixed (at_two ((REAL x) REAL: x * x), 0, 3), newline))
END
```
```output
1.414 4.000
```

With `PURE PROC m` write the declarer: `PURE PROC (REAL) REAL m = sqrt`.

`whole` takes a number of any size. Where a `PURE PROC (INT, INT) STRING` is required, a text that calls it serves:

```algol68 refused E-MODE-3
BEGIN
  PURE PROC (INT, INT) STRING text = whole;
  SKIP
END
```

```algol68 program
BEGIN
  PURE PROC (INT, INT) STRING text = (INT n, width) STRING: whole (n, width);
  print ((text (42, 0), newline))
END
```
```output
42
```

It is the name that is taken, not a value:

- After `PROC (REAL) REAL s = sqrt` the name `s` is that of an unqualified routine.
- A routine `sqrt` of your own is not the standard one.
- `random` and the transput routines are never taken: they share a state, or a file.

### `E-MODE-113`

A choice that stands where a `BOOL` or an `INT` is wanted has no alternative that yields one. Such places are
conditions, subscripts, bounds and the counts of loops.

```algol68 refused E-MODE-113
BEGIN
  BOOL b = TRUE;
  IF (b | 1 | 2) THEN print (("yes", newline)) FI
END
```

Elsewhere such a choice has another code: `E-MODE-125` where it is subscripted or called, `E-MODE-127` as an operand.

### `E-MODE-136`

A variable, a generator and a mode declaration need bounds (RR 4.6.1.j, 4.2.1.b). In a mode declaration that holds
outside `REF`, unions and the modes of routines.

```algol68 refused E-MODE-136
BEGIN
  MODE LINE = [] CHAR;
  LINE l;
  SKIP
END
```

Write `FLEX [1 : 0] CHAR` for a row that grows, or `REF [] CHAR` for a name of one.

### `E-MODE-137`

A formal declarer has no bounds and no `FLEX`. Such are the declarers of parameters, of results, of identity
declarations and of casts.

```algol68 refused E-MODE-137
BEGIN
  PROC sum = ([1 : 3] INT a) INT: a[1] + a[2] + a[3];
  print ((whole (sum ((1, 2, 3)), 0), newline))
END
```

- `FLEX` stands in an actual declarer and behind `REF`.
- A virtual declarer, as behind `REF`, has no bounds.
- A mode indication of a flexible mode, such as `STRING`, may stand in a formal declarer.

### `E-MODE-147`

Without a mode behind `PROC`, or a plan behind `OP`, a declaration declares a routine.

| Declaration | What its source must be |
|---|---|
| `PROC f = ...` | a routine text; PA/68 takes any other routine too, a second name (spec/manifest.md section 12) |
| `PROC f := ...`, `OP X = ...` | a routine text |

```algol68 refused E-MODE-147
BEGIN
  PROC twice = (INT n) INT: 2 * n;
  PROC f := twice;
  print ((whole (f (2), 0), newline))
END
```

Write the mode out: `PROC (INT) INT f := twice`.

- A value of another mode is refused: `PROC n = 3`, `PROC v := 3`, `OP X = 3`.
- So is a variable that holds a routine: `PROC w = v`, where `v` is a procedure variable.
- It is not told behind an error of the parser or of the mode pass.

### `E-MODE-149`

`VOID` is no mode (RR 1.2.1.R). It is written for

- the yield of a routine or an operator: `PROC VOID`, `(INT n) VOID: ...`;
- a cast: `VOID (...)`;
- a constituent of a union, and its specification without an identifier: `(VOID): ...`;
- the declaration of an indication for it: `MODE NOTHING = VOID`. The indication may stand in the same places.

```algol68 refused E-MODE-149
BEGIN
  PROC (VOID) INT next = INT: 3;
  print ((whole (next, 0), newline))
END
```

A routine without parameters is written without them: `PROC INT next`.

### `E-MODE-152`

An operator declared `PURE` takes a routine text, whose purity the compiler checks (Foundation §6.3). Another pure
routine is called in such a text:

```algol68 program
BEGIN
  PURE PROC (REAL) REAL c_floor = NEST PURE C "floor";
  PURE OP (REAL) REAL FLOOR = (REAL x) REAL: c_floor (x);
  print ((fixed (FLOOR 2.5, 0, 1), newline))
END
```
```output
2.0
```

These are refused, as `PURE OP (REAL) REAL FLOOR = c_floor` is: the name of a routine, a hole, a choice, a call, an
element of a row, a text in parentheses.

### `E-MODE-148`

The limit is 2^31 - 16 bytes. [The manifest](../../spec/manifest.md#values-of-two-gibibytes) says what is counted and
what is taken.

| Refused | Where |
|---|---|
| a value of a mode of that size, a name of one, a row of such elements | natively, on the interactive engine and in its session |
| the values that a routine holds at once, where they take so much together | the same |
| what one unit hands on, such as the arguments of a call, where it takes so much together | the same |
| such a value that a C function is given or yields, also behind a name, and such a C object | every engine |

```algol68 refused E-MODE-148
BEGIN
  MODE A = STRUCT (LONG REAL p, q, r, s, t, u, v, w),
    B = STRUCT (A p, q, r, s, t, u, v, w),
    C = STRUCT (B p, q, r, s, t, u, v, w),
    D = STRUCT (C p, q, r, s, t, u, v, w),
    E = STRUCT (D p, q, r, s, t, u, v, w),
    F = STRUCT (E p, q, r, s, t, u, v, w),
    G = STRUCT (F p, q, r, s, t, u, v, w),
    H = STRUCT (G p, q, r, s, t, u, v, w),
    Table = STRUCT (H p, q, r, s, t, u, v, w);
  PROC (REF Table) INT fill = NEST C "fill_table";
  print ((fill (HEAP Table), newline))
END
```

Put the parts into a row: a row is as large as the machine's memory allows. Or hold them behind names, `REF H p`.
