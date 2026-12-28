# Refused in deterministic bodies, case by case

What a deterministic body and a pure routine text may not do, with examples. The rules are in the Foundation, sections 5
and 6; [Purity](../purity.md) has the routines and operators of the standard prelude that are allowed.

## What these texts are

| Text | Its construct |
|---|---|
| a deterministic body | a unit of a `DPAR`, the body of a `DPAR FOR`, an `ASYNC` clause |
| a pure routine text | the text of a `PURE PROC` or `PURE OP` |

Inside a body an identifier from outside is a *value*, taken when the body starts.

After `ASYNC` the whole clause is the body: the condition of an `IF`, the enquiry of a `CASE` and the bounds of a
`DPAR FOR` stand under the same rules.

## Jumps and identifiers

### `E-CAP-3`

A jump may not leave the text. `stop` and `fin` are labels outside every body, so a jump to them is refused too.

```algol68 refused E-CAP-3
BEGIN
  [] INT a = DPAR FOR i TO 3 DO IF i > 2 THEN stop FI; i OD;
  print ((whole (a[1], 0), newline))
END
```

A jump where a pure routine is required is refused as well: the routine would leave itself.

### `E-EFF-1`

A variable from outside is a value in the body, so nothing can be assigned to it there.

```algol68 refused E-EFF-1
BEGIN
  INT sum := 0;
  [] INT a = DPAR FOR i TO 3 DO sum +:= i; i OD;
  print ((whole (sum, 0), newline))
END
```

Let the body yield what it finds, and add behind the loop:

```algol68 program
BEGIN
  INT sum := 0;
  [] INT a = DPAR FOR i TO 3 DO i OD;
  FOR i TO UPB a DO sum +:= a[i] OD;
  print ((whole (sum, 0), newline))
END
```
```output
6
```

It is told also

- where a choice clause yields the name;
- for a variable in a bound of a mode that is declared outside and applied in the body, at any depth of the mode. The
  error stands at the application in the body, and names both modes.

## Effects

### `E-EFF-2`

| What is refused | Note |
|---|---|
| a call of a transput routine | also its application as a value |
| a value of a transput mode: `FILE`, `CHANNEL`, or a structure, row, union or name that holds one | also where it is voided |
| a format | everywhere |

A routine with a `FILE` parameter holds no file, and is no such value.

### `E-EFF-4`

A routine that comes from outside the text must be known to be pure to be called there.

```algol68 refused E-EFF-4
BEGIN
  PROC square = (INT n) INT: n * n;
  [] INT a = DPAR FOR i TO 3 DO square (i) OD;
  print ((whole (a[3], 0), newline))
END
```
```algol68 program
BEGIN
  PURE PROC square = (INT n) INT: n * n;
  [] INT a = DPAR FOR i TO 3 DO square (i) OD;
  print ((whole (a[3], 0), newline))
END
```
```output
9
```

#### A routine declared inside the text

It may be a plain `PROC`, and may be called and handed on. Its own text is checked with the one around it:

```algol68 program
BEGIN
  [] INT a = DPAR FOR i TO 3 DO PROC square = (INT n) INT: n * n; square (i) OD;
  print ((whole (a[3], 0), newline))
END
```
```output
9
```

#### In a body and in a pure routine text

| What is refused | How |
|---|---|
| a routine from outside whose mode is no `PURE PROC` | called, or applied as an operator; where it is handed on, that is `E-CAP-1` |
| a routine of the standard environment that is not in [the pure set](../purity.md) | called, or applied as a value, because a call through another name would not be checked |
| a call whose primary is a clause or another call that may yield a routine not known to be pure | called |
| a variable of the standard environment | applied |
| a hole onto C that is not marked `PURE` | wherever it stands |

#### In a pure routine text alone

A pure text may receive a routine that is not known to be pure, hand it on and yield it. It may not call it:

```algol68 refused E-EFF-4
BEGIN
  PURE PROC twice = (PROC (INT) INT f, INT n) INT: f (f (n));
  PROC inc = (INT n) INT: n + 1;
  print ((whole (twice (inc, 1), 0), newline))
END
```

Give the parameter a `PURE PROC` mode, and it may be called:

```algol68 program
BEGIN
  PURE PROC twice = (PURE PROC (INT) INT f, INT n) INT: f (f (n));
  PURE PROC inc = (INT n) INT: n + 1;
  print ((whole (twice (inc, 1), 0), newline))
END
```
```output
3
```

##### Which routines may not be called

| The routine is | Why |
|---|---|
| a parameter of the pure text that is no `PURE PROC`, or a second name for it | the caller may give any routine |
| what a name refers to | any routine may have been assigned |
| a field or an element of a value, an identifier of a conformity clause | which routine it holds is not seen |
| the yield of a call | see below |

The same holds for giving such a routine to a routine of the text that may call it.

##### The yield of a call

It may be called where the routine that yields it is

- a routine text declared inside the pure text, or a standard routine;
- and one whose every yield may be called.

That is judged by the text of the routine, not by what the call gives it.

### `E-EFF-7`

A `DPAR`, a `DPAR FOR` and an `ASYNC` take their mode from the place they stand in, as a display does. An operand, the row
in front of a subscript, a condition and a statement give none.

```algol68 refused E-EFF-7
BEGIN
  INT n = 1 + AWAIT (ASYNC (2));
  print ((whole (n, 0), newline))
END
```

Declare the value first, or write a cast:

```algol68 program
BEGIN
  FUT INT two = ASYNC (2);
  INT n = 1 + AWAIT two, m = UPB [] INT (DPAR FOR i TO 3 DO i * i OD);
  print ((whole (n, 0), " ", whole (m, 0), newline))
END
```
```output
3 3
```

#### Beside another alternative

In a choice another alternative may give the mode: `AWAIT (c | f | ASYNC (2))` is right where `f` is a future.

The operand of `LWB`, `UPB` and `ELEMS` may be a row of any mode. So a row beside a `DPAR FOR` there gives it no mode, and a
cast is needed.

#### Where the mode is another one

`INT i = ASYNC (2)` and `INT i = DPAR FOR j TO 3 DO j OD` are this code too. For a `DPAR` there it is `E-MODE-130`, as for a
display.

### `E-EFF-100`

A bound of a mode can be a routine of its own, which belongs to the place where the mode is declared. An `ASYNC` clause
or a pure routine text cannot apply such a mode from outside.

```algol68 refused E-EFF-100
BEGIN
  MODE LINE = [1 : (INT n = 3; n * 2)] INT;
  FUT INT f = ASYNC (LINE l; l[1] := 5; l[1]);
  print ((whole (AWAIT f, 0), newline))
END
```

A bound is a routine where it

- declares, loops, generates locally or holds a routine text;
- applies its own mode again.

A plain bound that leads to such a one counts too. Declare the mode inside the text, or give the bound's value a name
before the mode.

A unit of a `DPAR` and the body of a `DPAR FOR` may apply such a mode.

### `E-PURE-1`

A pure routine text reads no variable from outside, not even under `SNAPSHOT`, nor through a bound of a mode that it
applies, at any depth.

```algol68 refused E-PURE-1
BEGIN
  INT step := 2;
  PURE PROC next = (INT n) INT: n + step;
  print ((whole (next (1), 0), newline))
END
```

Hand the value on as a parameter, or declare it as a constant: `INT step = 2`.
