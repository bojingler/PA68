# Traps, with what PA/68 says

The list is in `SKILL.md`; here is each trap with a text that shows it. A refused text names the code PA/68 gives
it, a failing program the failure; each is run by `make check-skill` as it stands.

## `AND` and `OR`

`AND` and `OR` are operators: both operands are elaborated, there is no short circuit. Never guard a subscript or a
call with them; write a brief conditional, `(i <= UPB a | a[i] = 3 | FALSE)`. (`ANDTH` and `OREL` are extensions
of other dialects.)

```algol68 fails F-bounds
BEGIN
  [1 : 3] INT a := (1, 2, 3);
  INT i := 4;
  IF i <= UPB a AND a[i] = 3 THEN print (("found", newline)) FI
END
```

## Comments

A `#` inside a `#` comment ends it; the word `COMMENT` inside a bold comment ends that one.

```algol68 refused E-LEX-102
BEGIN
  # a remark about # the number #
  print ((1, newline))
END
```

## Apostrophes in strings

An apostrophe in a string denotation is a string break (`''` is one apostrophe in the Report's representation, but
PA/68 knows no other break): write messages without them, "the trimmed row" for "the trim's row". A string
denotation stays on one line.

```algol68 refused E-LEX-105
BEGIN print (("it's", newline)) END
```

## A malformed UTF-8 sequence, and U+FFFD

A source is UTF-8. A malformed sequence is `E-LEX-100` wherever it stands, in a comment, a pragmat, a string, a format
text and the prose of a Markdown source. The tools read it as the replacement character U+FFFD, so a U+FFFD written in
a source is refused as well, in the comment and in the string here:

```algol68 refused E-LEX-100
BEGIN
  # a stray � in a remark #
  print (("not �", newline))
END
```

A string writes the replacement character as the break `'(uFFFD)`:

```algol68 program
BEGIN STRING s = "a'(uFFFD)b"; print ((whole (ABS s[2], 0), newline)) END
```
```output
65533
```

## Strings have no escapes

A backslash in a string denotation is a character like any other; a quote is written twice. A new line is `newline`
in a transput list and `REPR 10` in a text.

```algol68 program
BEGIN
  print (("say ""hi""", newline));
  print (("a\nb", " has ", whole (ELEMS "a\nb", 0), " characters", newline))
END
```
```output
say "hi"
a\nb has 4 characters
```

## Bold words fold

A mode or a module may not be named by a reserved word, and bold words fold: `In`, `Out`, `Fi`, `If`, `Long`,
`Pure` and `Nest` are `IN`, `OUT`, `FI`, `IF`, `LONG`, `PURE`, `NEST`.

```algol68 refused E-SYN-14
BEGIN
  MODE In = STRUCT (INT a, b);
  SKIP
END
```

## Labels

No declaration behind a label of the same serial clause (RR 3.2.1.b): put what follows the label into a clause of
its own.

```algol68 refused E-SYN-35
BEGIN
  INT n := 0;
again:
  INT k = n + 1;
  n := k;
  IF n < 3 THEN GOTO again FI
END
```

The enquiry of a choice clause (behind `IF`, `ELIF`, `CASE`, `OUSE`, the opening parenthesis of a brief clause, `|:`)
and a `WHILE` part have no labels and no `EXIT` (RR 3.4.1.c, 3.5.1.g): nothing jumps back into an enquiry. A clause
enclosed there keeps its labels, as in `WHILE (again: n +:= 1; (ODD n | GOTO again | n < 3)) DO`.

```algol68 refused E-SYN-63
BEGIN
  INT n := 0;
  WHILE again: n +:= 1; n < 3 DO
    IF ODD n THEN GOTO again FI
  OD
END
```

Behind `EXIT` stands a label (RR 3.2.1.b): the clause is completed there, and what follows is reached only by a jump
to that label. A unit behind `EXIT` without one is refused.

```algol68 refused E-SYN-41
BEGIN
  INT n := 0;
  n +:= 1 EXIT n +:= 2
END
```

In front of `EXIT` stands a unit, whose value completes the clause: a declaration there is refused as well.

```algol68 refused E-SYN-41
BEGIN
  INT y = BEGIN INT x = 1 EXIT there: 2 END;
  print ((y, newline))
END
```

A jump is a routine only where a routine without parameters is wanted (RR 5.4.4.2). Where one with parameters is wanted,
as for the events of a file, it is taken at once. Write the routine: `(REF FILE f) BOOL: GOTO done`.

```algol68 warns W-jump
BEGIN
  INT n := 0;
  on_logical_file_end (stand_in, GOTO done);
  n := 1;
done:
  print ((whole (n, 0), newline))
END
```
```output
0
```

## Empty clauses and `SKIP`

A clause has a unit in it and at its end: `IF c THEN FI`, `DO OD` and `BEGIN INT k = 1 END` are not ALGOL 68; write
`SKIP`. `SKIP` is a unit and nothing less: `x + SKIP` is refused (`E-SYN-45`).

```algol68 refused E-SYN-41
BEGIN
  INT k = 1;
  IF k > 0 THEN FI
END
```

```algol68 refused E-SYN-45
BEGIN INT x := 1; print ((x + SKIP, newline)) END
```

```algol68 refused E-SYN-42
BEGIN INT k = 1 END
```

A semicolon before a closing symbol is no part of the Report's syntax either; PA/68 takes it as absent and warns.

```algol68 warns W-separator
BEGIN
  print (("fine", newline));
END
```
```output
fine
```

## A structure of one field

A structure of one field has no display (a collateral clause has two units at least): give it a maker routine,
`PROC box = (INT v) Box: BEGIN Box b; value OF b := v; b END`.

```algol68 refused E-MODE-110
BEGIN
  MODE Box = STRUCT (INT value);
  Box b = (3);
  SKIP
END
```

## Declarers

Declarers are of three kinds. A variable and a generator take an actual declarer, whose rows have bounds
(`[1 : n] INT a`, `FLEX [1 : 0] CHAR s`, `LOC [1 : 3] REAL`); an identity, a parameter, a yield, a cast and a
constituent of a union take a formal one, without bounds (`[] INT x = (1, 2, 3)`); behind `REF` the declarer is
virtual. The declarer of a mode declaration is actual too (RR 4.2.1.b): give a row field its bounds,
`MODE Bag = STRUCT (FLEX [1 : 0] INT items)` for a row of any length, or name a row another owns with `REF []`;
`MODE Bag = STRUCT ([] INT items)` is refused (`E-MODE-136`). In a union and in a routine mode a row takes no bounds
(`MODE Writer = PROC (REF [] CHAR) INT`).

```algol68 refused E-MODE-136
BEGIN [] INT c; SKIP END
```

```algol68 refused E-MODE-136
BEGIN MODE Bag = STRUCT ([] INT items, INT n); SKIP END
```

```algol68 refused E-MODE-137
BEGIN [1 : 3] INT x = (1, 2, 3); SKIP END
```

A formal declarer specifies the row without `FLEX`: a mode indication of a flexible mode there names the deflexed
mode, so `PROC (STRING) INT` is `PROC ([] CHAR) INT`, `UNION (STRING, INT)` is `UNION ([] CHAR, INT)` and
`STRING s = "ab"` declares `s` of the mode `[] CHAR`. The declarer after `FUT` is formal wherever `FUT` stands, a
variable and a generator included (`FUT [] INT f;` holds a completed future): bounds or `FLEX` there are `E-SYN-55`.

```algol68 refused E-SYN-55
BEGIN FUT [1 : 3] INT f; SKIP END
```

`FLEX` stands in an actual declarer and behind `REF` only: in a formal one it is `E-MODE-137` (write `[] INT`, or
`REF FLEX [] INT` for a name of a flexible row).

```algol68 refused E-MODE-137
BEGIN PROC p = (FLEX [] INT a) INT: UPB a; SKIP END
```

## Two spellings of one mode

`STRING` in a formal declarer is `[] CHAR`, so `PROC (STRING) VOID` and `PROC ([] CHAR) VOID` are one mode, and so
are `FUT STRING` and `FUT [] CHAR` (other implementations keep them apart). A conformity clause whose specifiers name
both takes the first; an operator declared on one hides one outside on the other; a union of both is of one mode
(`E-MODE-103`), and two operators of one range on them are `E-ID-7`. Write each mode once, in one spelling.

```algol68 program
BEGIN
  PROC ([] CHAR) VOID show = ([] CHAR s) VOID: print ((s, newline));
  UNION (PROC (STRING) VOID, INT) u := show;
  CASE u IN (PROC (STRING) VOID p): p ("one mode") OUT print (("other", newline)) ESAC
END
```
```output
one mode
```

```algol68 refused E-MODE-103
BEGIN UNION (PROC (STRING) VOID, PROC ([] CHAR) VOID) u = SKIP; SKIP END
```

## A routine declared without its declarer

`PROC f = ...` and `PROC f := ...` declare a routine, and their source is a routine text (RR 4.4.1); so does an
operation without a plan. A value of another mode is declared with its declarer (`INT n = 3`): `PROC n = 3` is
refused. PA/68 takes any routine as the source of the identity form, a second name (`PROC h = table[2]`); a procedure
variable and an operation without a plan take a routine text, or else their declarer or plan
(`PROC (INT) INT g := p`). `PURE PROC f := ...` is no declaration (`E-SYN-59`): write `PURE PROC (INT) INT f := ...`.

```algol68 refused E-MODE-147
BEGIN PROC n = 3; SKIP END
```

An identity declaration has no generator: `LOC INT x = 3` and `HEAP PROC f = INT: 1` are refused (`E-SYN-60`). Write
`INT x = 3` for a value, `LOC INT x := 3` for a variable.

```algol68 refused E-SYN-60
BEGIN LOC INT x = 3; SKIP END
```

```algol68 program
BEGIN
  [] PROC (INT) INT table = ((INT x) INT: x + 1, (INT x) INT: x * 2);
  PROC h = table[2];
  PROC f := (INT x) INT: x - 1;
  print ((whole (h (5), 0), " ", whole (f (5), 0), newline))
END
```
```output
10 4
```

## Transient names

The name of an element or of a part of a flexible row (a `FLEX` row, a `STRING` variable) is transient (RR
2.1.3.6.c): use it where it stands (`a[i] := x`, `x := a[i]`, `f OF a[i] := y`), never keep it: no
`REF INT r = a[i]`, no `p (a[i])` for a `REF INT` parameter, no `a[i] +:= 1` (write `a[i] := a[i] + 1`), no
`read (a[i])`, no trim of it handed to a `REF [] M` parameter. The element of a fixed row is an ordinary name, also
where the element is itself flexible (`[1 : n] STRING lines; REF STRING l = lines[k]`).

```algol68 refused E-MODE-145
BEGIN
  FLEX [1 : 3] INT a := (1, 2, 3);
  a[2] +:= 1;
  SKIP
END
```

## Sizes

A value of another size is not coerced: `LONG INT x := 1` is refused; write `LONG 1`, `LENG i`, and `SHORTEN` on the
way back. `LONG LONG INT` is as wide as `LONG INT` but another mode: `LENG` makes one of the other. And `LONG` and
`SHORT` are no operators; `SHORT BIN n` reads as the declarer `SHORT BIN`: write `SHORTEN BIN n`.

```algol68 refused E-MODE-110
BEGIN LONG INT x := 1; SKIP END
```

The sizes stop at `LONG LONG` and `SHORT SHORT SHORT` (`BYTES` at `SHORT SHORT`): a declarer or a denotation beyond is
refused; the switch `--fold-sizes` reads it as the longest or the shortest size, one mode with it.

```algol68 refused E-SYN-61
BEGIN LONG LONG LONG INT x = LONG LONG 1; SKIP END
```

An operator takes operands of one size, as the Report declares it: lengthen the shorter one first (`LENG` and
`SHORTEN` take complex numbers too).

```algol68 refused E-MODE-127
BEGIN LONG INT x = LONG 2; INT i = 3; print ((whole (x * i, 0), newline)) END
```

```algol68 program
BEGIN
  INT i = 3;
  LONG INT x := LENG i;
  LONG LONG INT y := LENG x + LONG LONG 1;
  print ((whole (y, 0), " ", whole (SHORTEN SHORTEN y, 0), newline))
END
```
```output
4 4
```

## Denotations

A radix denotation (`16rff`, `2r1010`) is a `BITS` value, not an integer: `ABS 16rff` is 255. A denotation must fit
its mode (`E-MODE-139`); zeros before it count for nothing.

```algol68 refused E-MODE-110
BEGIN INT k = 16rff; SKIP END
```

```algol68 refused E-MODE-139
BEGIN INT k = 99999999999999999999; SKIP END
```

## Unions and conformity clauses

The constituents of a union are a set (`UNION (INT, REAL, INT)` is a union of two), of two modes at least
(`UNION (INT, INT)` is `E-MODE-103`), and none may be a name or a parameterless routine of another constituent or
of a union of the others: `UNION (INT, REF INT)` could be united either way.

```algol68 refused E-MODE-138
BEGIN MODE U = UNION (INT, REF INT); SKIP END
```

```algol68 refused E-MODE-103
BEGIN UNION (INT, INT) u; SKIP END
```

A conformity clause without `OUT` that misses a constituent does nothing for a value of it (RR 3.4.2): name every
constituent, or write `OUT SKIP` where the omission is meant.

```algol68 warns W-conformity
BEGIN
  UNION (INT, REAL, STRING) v := "text";
  CASE v IN
    (INT i): print (("an integer", newline)),
    (REAL x): print (("a real", newline))
  ESAC;
  print (("done", newline))
END
```
```output
done
```

## Operators

An operator has one operand or two, and a symbol that begins with `<`, `>`, `/`, `=` or `*` is dyadic (`E-ID-6`). Two
declarations of one operator in one range must not take operands that are firmly related (a value and its name, a
mode and a union it unites into, two unions with a constituent in common): `E-ID-7`. A priority is one digit from 1 to 9 (`E-SYN-40`). An operator declared
in an inner range hides every outer one of its symbol with firmly related operands. In one range a bold word is a
mode, a module or an operator, one of them.

```algol68 refused E-ID-7
BEGIN
  OP NEG = (INT a) INT: - a;
  OP NEG = (REF INT a) INT: - a;
  SKIP
END
```

```algol68 refused E-ID-7
BEGIN
  OP KIND = (UNION (INT, BOOL) u) INT: 1;
  OP KIND = (UNION (INT, CHAR) u) INT: 2;
  SKIP
END
```

```algol68 refused E-ID-6
BEGIN OP < = (INT a) INT: - a; SKIP END
```

```algol68 refused E-SYN-40
BEGIN PRIO MAX = 10; SKIP END
```

## Brief choice clauses

A brief choice clause is of one kind all through: an integral enquiry chooses among two units at least
(`(k | a, b | c)`), a truth value between two parts.

```algol68 refused E-MODE-143
BEGIN INT k = 1; print (((k | "one" | "other"), newline)) END
```

The same holds for `CASE`: its in part is two units or more, separated by commas. A series there goes into a
closed clause (`CASE k IN (a; b), c ESAC`), and a single unit is a conditional clause (`--gnu` takes a single unit,
as GNU Algol 68 does). A specified unit of a conformity clause is followed by a comma, not a
semicolon, and stands in the in part: the out part (`OUT`, the second `|`) is a serial clause, and a further alternative
goes behind a comma or behind `|:` and an enquiry.

```algol68 refused E-SYN-62
BEGIN INT k = 1; CASE k IN print ("one"); print (newline) ESAC END
```

An enquiry, both parts of a conditional clause, an out part and the `WHILE` and `DO` parts of a loop are series: semicolons
stand between their units, and a display there has its parentheses (`THEN (6, 5)`).

```algol68 refused E-SYN-100
BEGIN BOOL b = TRUE; print ((IF b THEN 6, 5 ELSE 7 FI, newline)) END
```

A case or a conformity clause goes on with `OUSE` and `OUT`, a conditional clause with `ELIF` and `ELSE`.

```algol68 refused E-SYN-10
BEGIN INT k = 3; print ((CASE k IN "one", "two" ELSE "many" ESAC, newline)) END
```

## Rows

A row may have no elements, with any bounds; the number of elements is `ELEMS a`, never `UPB a - LWB a + 1`
(it wraps for bounds far apart). Do not trim a row only to move its lower bound (`a[@ 1]`): read
`a[LWB a + (i - 1)]`. Where a row may end at the largest integer, a loop written by hand counts from 0 below the
number of elements: `i > UPB a` as its end test never becomes true there. A row assigned to a row name must have its
bounds: `[0 : 2] CHAR t := "abc"` fails, the
string being `[1 : 3]`; write `"abc"[@ 0]`.

```algol68 fails F-bounds
BEGIN
  [0 : 2] CHAR t := "abc";
  SKIP
END
```

A row of rows is not a row of two dimensions: `[] [] INT` has rows of their own lengths as elements, walked with
`UPB rows[i]`, while `[, ] INT` is rectangular and has `2 UPB m`. `2 UPB` of a row of rows fails.

```algol68 fails F-bounds
BEGIN
  [] [] INT rows = ((1, 2), (3, 4, 5));
  print ((whole (UPB rows[2], 0), newline));
  [1 : 2, 1 : 3] INT m;
  print ((whole (2 UPB m, 0), newline));
  print ((whole (2 UPB rows, 0), newline))
END
```
```output
3
3
```

`FLEX` makes the number of elements free, not their shape: the elements of `FLEX [1 : 0] [1 : 3] CHAR lines` are
rows of three characters for good, also while the row is empty. Where the elements must vary, make them flexible
too (`FLEX [1 : 0] STRING`).

```algol68 fails F-bounds
BEGIN
  FLEX [1 : 0] [1 : 3] CHAR lines;
  lines := ("abc", "def");
  print ((lines[2], newline));
  lines := "abcd"
END
```
```output
def
```

## Characters

`REPR` of an integer that is no character (a surrogate, a number beyond `max_abs_char`) fails: a loop over all codes
leaves out 55296 to 57343.

```algol68 fails F-undefined-value
BEGIN CHAR c = REPR 55296; print ((whole (ABS c, 0), newline)) END
```

## Elaboration order

- A declaration is elaborated where it stands. A routine that a statement calls (directly, or through the routines
  it calls) is declared before that statement; an identifier applied before its declaration is elaborated is
  warned (`W-before`) where the compiler sees it and fails with `F-undefined-value`, which names it, where it is
  elaborated. A statement added to a long body goes behind the last declaration it
  reaches. The declarer of a mode is elaborated where the mode is applied: an identifier in its bound is applied
  there, so `MODE Line = [1 : width] CHAR` may stand before `INT width = 4`, and the mode is applied behind it.
- The units of a collateral clause and the elements of a display are elaborated in an order the Report leaves
  open (PA/68 takes them in the order written; another implementation may not): a piece with a side effect is
  computed into an identity first.
- The actual parameters of a call and the operands of a formula are elaborated in an environ of their own (RR
  5.4.3.2.a, 5.4.2.2): `f (LOC INT := 1)` hands `f` a name that lives as long as the call. The routine may use it,
  not keep it, and a routine may not yield a name of its own locals, also where the caller only wants the value:

```algol68 fails F-scope
BEGIN
  PROC fresh = REF INT: LOC INT := 3;
  INT v = fresh;
  print ((whole (v, 0), newline))
END
```

- A bound of a mode declaration is elaborated where the mode is applied, every time, in an environ around that of
  the declaration (RR 4.6.2.a): `MODE Line = [1 : width] CHAR` reads `width` at each application.
- A name made by a heap generator is older than every range of the program (RR 5.2.3.2.a): a routine that applies
  a declaration of the program, even of its outermost range, cannot be assigned to it.

```algol68 fails F-scope
BEGIN
  INT base := 40;
  HEAP PROC (INT) INT p := (INT k) INT: base + k;
  print ((whole (p (2), 0), newline))
END
```

## Undefined values and the layout of numbers

- A new variable and the elements of a new row hold the *zero pattern* of their mode until they are written: zeros,
  `FALSE`, blanks for characters, `NIL` for names. The Report leaves them undefined, and other implementations hand
  out something else: write what is read before it is read where the program is to run there too.
- A routine, a future and a united value that nobody gave have no such pattern. A call of the routine and `AWAIT` of
  the future fail (`F-undefined-value`).
- `print (i)` writes an integer in `int_width + 1` positions with its sign (`+42` behind 17 blanks), a real in
  floating form: print through `whole (i, 0)`, `fixed (x, 0, 2)` and `float` when the layout matters.
- `fixed (x, 0, n)` and `whole (i, 0)` write the shortest text: `fixed (0.5, 0, 2)` is `.50`, with no zero before
  the point.

```algol68 program
BEGIN
  print ((whole (42, 0), " ", whole (42, 6), " ", fixed (3.14159, 0, 2), " ", fixed (0.5, 0, 2), " ",
          float (1234.5, 10, 3, 2), " ", whole (ROUND 2.5, 0), " ", whole (ROUND -2.5, 0), newline))
END
```
```output
42    +42 3.14 .50 +12.345e+2 3 -3
```

```algol68 program
BEGIN
  [1 : 3] CHAR name; [1 : 2] INT count; REF INT link; [1 : 2] BOOL done;
  print (("<", name, ">", whole (count[2], 0), (REF INT (link) IS NIL | " nil " | " set "), done, newline))
END
```
```output
<   >0 nil FF
```
