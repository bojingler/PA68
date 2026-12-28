# Warnings and failures, case by case

The warnings of the compiler and the failures of a run whose condition has several cases.

## Warnings

### `W-before`

The compiler sees that an application is, or may be, reached before its declaration is elaborated. If the run comes
there, it fails with `F-undefined-value`.

```algol68 fails F-undefined-value
BEGIN
  INT b = a + 1;
  INT a = 1;
  print ((whole (b, 0), newline))
END
```

#### Which applications

| Applied | How |
|---|---|
| an identifier, an operator | in a unit |
| a module declared in a range | in an access clause that invokes it, or in the head of a module that such a clause invokes |
| a mode with a bound that is a routine of its own | by an actual declarer |

#### How it is reached

- directly;
- through calls of routines;
- through a routine text that is called where it stands, as in `INT x = (INT: x + 1)`. The message says "through a
  routine text";
- through the declarer of a mode, which is elaborated where the mode is applied, by an actual declarer or by the
  declarer of another mode. The message says "through the mode";
- behind a jump that passes over the declaration. That counts also for a routine or module text that is applied behind
  the label, wherever it stands.

#### In a session

An input that applies what a jump of an earlier input passed over gets no warning. It fails at the application.

### `W-jump`

A jump yields a routine only where a routine without parameters is required. Everywhere else it is taken where it stands
(RR 5.4.4.2). The event routine of a file has a parameter, so this jump leaves before anything is read:

```algol68 warns W-jump
BEGIN
  FILE f; STRING s := "12"; associate (f, s); INT n := 0;
  on_logical_file_end (f, GOTO done);
  get (f, n);
  done: print ((whole (n, 0), newline))
END
```
```output
0
```

To jump at the call, write a routine text whose unit is the jump, `(REF FILE f) BOOL: GOTO done` here. The warning shows
the text for the mode that is required.

It shows none where a pure routine is required, which no jump may leave (`E-CAP-3`), nor for a mode without a short spelling:
one that holds `SEMA`, is defined through itself or has very many parts.

For such a mode the routine text is written all the same.

#### Where it is told

It is told where the jump is the whole of what is given, for a routine of any mode with parameters:

- an actual parameter;
- the source of a declaration or of an assignation;
- a constituent of a display;
- each of these in parentheses, `BEGIN` and `END` or a cast that hold nothing else.

It is silent where the jump is a branch of a choice, as in `(ok | handler | GOTO fail)`, the end of a series, or what a
routine text yields. There it is probably meant.

### `W-hidden`

A name means its nearer declaration, and that one hides what is declared under the name further out (RR 7.2.1.a). The
warning is told where the hidden one was probably meant.

#### A label that hides an identifier

Alone, the name of a label is a jump (RR 5.4.4.1), and `a` is no integer here:

```algol68 warns W-hidden
BEGIN
  INT a = 3;
  BEGIN
    print ((whole (1, 0), newline));
    print (a);
    a: SKIP
  END
END
```
```output
1
```

The warning names both places. Give the label or the integer another name; write `GOTO a` where the jump is meant.

#### A name of the library

Inside an access clause the names of the library's modules stand before those that the program declares outside it. Where
the modes fit, nothing is refused:

```algol68 warns W-hidden
BEGIN
  PROC compare = ([] CHAR a, b) INT: 42;
  print ((whole (compare ("a", "a"), 0), newline));
  ACCESS TEXTS (print ((whole (compare ("a", "a"), 0), newline)))
END
```
```output
42
0
```

The warning names the library's module and your declaration. It is told at the first use in each access clause, for
identifiers, modes and operators.

- Declare yours inside the access clause, or give it another name.
- A module of yours that declares the name: access it inside the clause.

It is silent for a name that the clause does not use, and where a module of yours hides a name of the library or of
another module of yours. [Your names and the library's](../libraries.md#your-names-and-the-librarys) has the cases.

### `W-pragmat`

The tools read these pragmats, and pass over every other:

- `PR check LIST PR`, `PR real exceptions ieee PR`, `PR real exceptions trap PR`;
- `PR link "name" PR`;
- `PR stop: revoke PR`;
- `PR main stack SIZE PR`, `PR task stack SIZE PR`.

For `PR profile ... PR` the message names `--report`.

### `W-stack`

- The program asks for less than one of its modules. The larger size is taken, and the message names the unit and both
  sizes.
- A stack pragmat stands in an input of a session, or in a module found for one. It is passed over, because a session's
  stacks are fixed when it starts.

## Failures

### `F-bounds`

- a subscript, a trim or a dimension that is outside its row;
- rows of other bounds assigned to a name that is not flexible;
- a display of rows whose rows have different bounds;
- a place outside 1 to `L bits width` in `ELEM` of bits, or outside 1 to `L bytes width` in `ELEM` of bytes: it is a
  subscript of their truth values or characters;
- more truth values than `L bits width` in `bits pack`, or a text too long for `bytes pack`.

The [`bounds` check](../options.md#the-checks) finds them. The reference interpreter always checks rows; `ELEM`,
`bits pack` and `bytes pack` it checks where the check is on.

### `F-division-by-zero`

| Division | When |
|---|---|
| an integral one: `%`, `%*`, `MOD`, `OVER` | always |
| a real or complex one | under the `real` check |
| a real or complex number to a negative power, where the positive power is zero | under the `real` check |
| zero to a negative real power | under the `real` check |

An integer to a negative power is `F-undefined-value`, zero included.

### `F-event-not-mended`

An event routine says that it has mended the condition, and it has not: the Report would ask it for ever.
[An event routine that changes nothing](../transput/events.md#an-event-routine-that-changes-nothing) has the rule.

| The routine | When it is told |
|---|---|
| of a line, a page or a file end | the condition holds again at the same position, and nothing of the file has changed |
| of a format's end | it yields `TRUE` and gave the file no other format |
| of a format's end | it yields `FALSE`, or there is none; the end is met again for the same value, and nothing of the file has changed |

The position is that of the program's call of the transput routine. The message names the position in the file.

### `F-implementation`

- a dimension with more than `max int` elements, a trim whose upper bound is no integer;
- `AWAIT` of a future that was cancelled;
- `release callback` of a callback that lives no more, or that `callback` did not make;
- a durable callback whose routine is not pure, called back inside a task;
- a construct that an engine does not have.

On the reference interpreter [in a browser](../web.md) it is also the first `LONG` real or complex number of the
program's text, and a call of a C function.

### `F-resource-exhaustion`

The machine stack, the data stack, the memory or another resource is at its end or lost, or a row is asked for that is
larger than the address space.

A device that is lost may end a program that [worked in its shared memory](../vec.md#the-one-failure-of-its-own), also
where its values were right.

[In a browser](../web.md) it is also the stack of the browser's engine, and its limit of memory. How to ask for a larger
stack is in [the pragmats](../options/pragmats.md#stacks).

### `F-scope`

| What happens | For instance |
|---|---|
| a value is assigned to a name of an older scope | a local name to a variable further out; a local value to a name on the heap |
| a yield is newer than the environ it leaves | a routine that yields a name of its own variable |
| the result of a future is newer than its scope | |
| a file calls an event routine, or a routine of its format, whose environ has ended | the message names the call that set the routine, or gave the file the format |
| a jump goes into a module's prelude that is done | |

### `F-undefined-value`

- `REPR` of an integer that is no character;
- an integer to a negative power (RR 10.2.3.3.p);
- a call of an undefined routine, and an event routine that nobody gave, where it is set;
- `AWAIT` of a future that nobody gave a computation;
- an application before its declaration is elaborated, which the message names: "the identifier x is applied before its
  declaration is elaborated". So it does for operators, modules and modes.
