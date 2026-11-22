# The Report's idioms, with programs

The rules are in `SKILL.md`; here is a program for each, run by `make check-skill` as it stands.

## Choose with the clause that fits the data

- A choice on a small integer code is a case clause, the alternatives in the order of the codes:
  `CASE kind IN stream_part, memory_part, fixed_part OUT undefined_part ESAC`. Three `ELIF`s that compare one
  subject with constants are a case clause waiting to be written.
- A choice on a united value is a conformity clause with an alternative for every constituent; constituents that
  share a treatment share a specifier, `(UNION (INT, REAL) n): ...`.
- A ladder of different tests is `IF ... ELIF ... FI` where it does things, and the brief form
  `(c1 | a |: c2 | b | d)` where it yields a value. A choice that yields a value is an expression:
  `x := (p | 1 | 0)`, not two assignations.
- Names that take one value take it in one chained assignation, `low := high := 0` (an assignation yields its
  name; the chain is read from the right). Chain only names and values, never a call.

## Name the question

A condition of any weight is a routine yielding `BOOL` whose name is the question (`is_empty (q)`,
`line_ended (f)`), so that the call reads as a sentence: `IF line_ended (f) THEN newline (f) FI`. Say the negative
with `NOT` at the call; do not declare a `not_ended` beside `ended`. A predicate assigns to nothing outside itself.

The program counts the kinds of character of a text with a predicate, a brief ladder, a case clause that yields the
name to count in, and a chained assignation; `describe` takes a united value apart, two constituents under one
specifier.

```algol68 program
BEGIN
  PROC is_digit = (CHAR c) BOOL: c >= "0" AND c <= "9";
  PROC kind_of = (CHAR c) INT: (is_digit (c) | 1 |: c = " " | 2 | 3);
  PROC describe = (UNION (INT, REAL, STRING) v) STRING:
    CASE v IN
      (UNION (INT, REAL) n): "a number",
      (STRING s): "a text of " + whole (UPB s, 0)
    ESAC;
  INT digits, blanks, others;
  digits := blanks := others := 0;
  STRING text = "pa 68";
  FOR i TO UPB text DO
    CASE kind_of (text[i]) IN digits, blanks OUT others ESAC +:= 1
  OD;
  print ((whole (digits, 0), " ", whole (blanks, 0), " ", whole (others, 0), newline));
  print ((describe (3), ", ", describe (2.5), ", ", describe ("abc"), newline))
END
```
```output
2 1 2
a number, a number, a text of 3
```

## A block that makes a value

A value that needs intermediate results is declared with a closed clause as its source: the intermediates are
identities of the block, its last unit is the value, nothing leaks into the range around, and an identity says
that the value is final. The same for a row filled by a loop.

```algol68 program
BEGIN
  REAL x1 = 1.0, y1 = 2.0, x2 = 4.0, y2 = 6.0;
  REAL distance =
    BEGIN
      REAL dx = x2 - x1;
      REAL dy = y2 - y1;
      sqrt (dx * dx + dy * dy)
    END;
  [] INT squares = BEGIN [1 : 5] INT s; FOR i TO 5 DO s[i] := i * i OD; s END;
  print ((fixed (distance, 0, 1), " ", whole (squares[5], 0), newline))
END
```
```output
5.0 25
```

## Alternatives in the mode

A routine that may yield a value or fail, or yields one of several kinds of value, says so in its mode with a
union, and the caller takes the alternatives apart with a conformity clause: no sentinel, no flag, no `NIL` to
test. Each alternative of the routine is united by the strong position of its yield. Name the union after the
question it answers. Where two alternatives would have one mode (two kinds of text), wrap one in a structure.
`UNION (M, VOID)`, with `EMPTY` for nothing, is the optional value.

```algol68 program
BEGIN
  MODE Result = UNION (REAL, STRING);
  PROC checked_sqrt = (REAL x) Result: (x < 0.0 | "negative argument" | sqrt (x));
  FOR k FROM -1 BY 2 TO 1 DO
    CASE checked_sqrt (k * 4.0) IN
      (REAL r): print ((fixed (r, 0, 2), newline)),
      (STRING message): print ((message, newline))
    ESAC
  OD
END
```
```output
negative argument
2.00
```

A value that is "an index, or one of a few special states" is such a union too, never an integer with reserved
negative codes: a routine that works on the plain case takes the plain mode, and a special state cannot reach it
unnoticed. Uniting happens in strong positions (the source of an assignation, an actual parameter, a yield, an
identity with its declarer); do not rely on it elsewhere.

## A choice clause may yield a name

A conditional, case or conformity clause whose alternatives are names yields a name, and may stand where a name
is wanted: `(x > 0 | positives | negatives) +:= 1`; so may a call that yields a name. Both alternatives must be
names of one mode: a value in one of them makes the clause a value.

```algol68 program
BEGIN
  INT positives := 0, negatives := 0;
  [] INT samples = (3, -1, 4, -1, -5, 9);
  FOR i TO UPB samples DO (samples[i] > 0 | positives | negatives) +:= 1 OD;
  print ((whole (positives, 0), " ", whole (negatives, 0), newline))
END
```
```output
3 3
```

## Behaviour as a value

When a code decides which action is done, the actions are a row of routines indexed by the code: selecting (the
subscript) is apart from doing (the deproceduring). Use it when the alternatives share one mode, the code maps
onto the row, and the common work stays outside; say what an invalid code does (the bounds check, or a catch-all
entry). Keep `IF` or `CASE` where the conditions are irregular or the alternatives tiny.

```algol68 program
BEGIN
  INT total := 0;
  [] PROC (INT) VOID action =
    ((INT n) VOID: total +:= n,
     (INT n) VOID: total -:= n,
     (INT n) VOID: total := 0);
  [] INT codes = (1, 1, 2, 3, 1), arguments = (5, 7, 2, 0, 4);
  FOR i TO UPB codes DO action[codes[i]] (arguments[i]) OD;
  print ((whole (total, 0), newline))
END
```
```output
4
```

## Orthogonality

Combine the mode constructors where the problem has the shape: rows of routines (dispatch and decision tables),
routines yielding routines, structures with routine fields (a strategy record), unions of structures (a variant
record), references to rows of references (a table of pointers). Linked data is a recursive mode; a tree is a union
of recursive structures, walked by a conformity clause. Declare an operator where it reads better than a routine
(`+` of points, `NORM`, `MAX`) and give a new word operator its priority with `PRIO`; keep the Report's
priorities for the standard symbols.

```algol68 program
BEGIN
  MODE Tree = UNION (INT, REF Branch);
  MODE Branch = STRUCT (Tree left, right);
  PROC branch = (Tree l, r) Tree: HEAP Branch := (l, r);
  PROC sum = (Tree t) INT:
    CASE t IN
      (INT leaf): leaf,
      (REF Branch b): sum (left OF b) + sum (right OF b)
    ESAC;
  PRIO MAX = 6;
  OP MAX = (INT a, b) INT: (a > b | a | b);
  PROC deepest = (Tree t) INT:
    CASE t IN
      (INT leaf): 0,
      (REF Branch b): 1 + (deepest (left OF b) MAX deepest (right OF b))
    ESAC;
  Tree t = branch (1, branch (branch (2, 3), 4));
  print ((whole (sum (t), 0), " ", whole (deepest (t), 0), newline))
END
```
```output
10 3
```

## Decision tables

Control that is a set of conditions crossed with a set of actions (a scanner's states, a protocol) is a decision
table: a row a condition or an action, a column a rule, and a small routine that performs the first rule whose
conditions hold. Conditions are routines yielding `BOOL`, actions routines yielding `VOID`; a rule's character is
`T` (holds, or is done), `F` (must not hold) or `-` (no matter). Adding a case is adding a column.

```algol68 program
BEGIN
  MODE Entry = STRUCT (UNION (PROC BOOL, PROC VOID) item, STRING rules);
  PROC decide = ([] Entry table) VOID:
    BEGIN
      INT columns = UPB rules OF table[1];
      BOOL done := FALSE;
      FOR column TO columns WHILE NOT done DO
        BOOL holds := TRUE;
        FOR row TO UPB table WHILE holds DO
          CHAR r = (rules OF table[row])[column];
          CASE item OF table[row] IN
            (PROC BOOL c): (r = "T" | holds := c |: r = "F" | holds := NOT c),
            (PROC VOID a): SKIP
          ESAC
        OD;
        IF holds THEN
          done := TRUE;
          FOR row TO UPB table DO
            CASE item OF table[row] IN
              (PROC VOID a): ((rules OF table[row])[column] = "T" | a),
              (PROC BOOL c): SKIP
            ESAC
          OD
        FI
      OD
    END;
  INT state := 1;
  CHAR next := "*";
  [] Entry table =
    ((BOOL: next = "*", "TT-"),
     (BOOL: state = 1,  "TF-"),
     (VOID: print (("star in state 1", newline)), "T--"),
     (VOID: print (("star elsewhere", newline)), "-T-"),
     (VOID: state := 2, "T--"),
     (VOID: print (("anything else", newline)), "--T"));
  decide (table);
  decide (table);
  next := "+";
  decide (table)
END
```
```output
star in state 1
star elsewhere
anything else
```
