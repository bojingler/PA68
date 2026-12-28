# Parallel clauses, deterministic bodies, futures and pure routines

PA/68 has two kinds of parallelism. The Report's parallel clause (`PAR`) with semaphores is concurrency: its
constituents share the program's names and synchronise on semaphores. The extensions (`DPAR`, `DPAR FOR`,
`ASYNC`) are deterministic: their bodies share nothing that changes, and a program yields the same values and the
same failure on every run, at every number of workers. The normative text is `spec/foundation_specification.md`
(4 for the Report's clauses, 5 and 6 for the extensions; 10.3.1 lists their codes). A compiled program runs tasks on
`PA68_WORKERS` threads (1 unless set); the reference interpreter runs them one after the other.

## The Report's parallel clause

- The constituents of a `PAR` are fibers of one thread: they take turns only where one waits, at a `DOWN` that
  halts it, at a parallel clause of its own, at its end, inside a call of a C function marked `BLOCKING`, and, in a
  compiled program, at a read that waits (the standard input, a pipe).
  Between those places a constituent runs alone, and the constituents start in the order they are written, so a
  program with semaphores can be traced by hand.
- A semaphore is `SEMA s = LEVEL 1`; `DOWN s` waits until the level is above zero and lowers it, `UP s` raises it.
- When every constituent is halted, the program fails with `F-deadlock` (status 72) and names where each waits: unless
  a C function is still out, or a durable callback (`foreign.md`) lives, which another thread may yet call.
- A parallel clause has two units at least, separated by commas: `PAR (work, SKIP)` for one constituent; `PAR (work)`
  and `PAR (a; b)` are refused (`E-SYN-57`).
- A jump out of a parallel clause ends the other constituents where they wait: nothing they would have done
  afterwards happens (an `UP`, a postlude of a module they invoked).
- A jump from one constituent to a label of a clause that another constituent elaborates (an event routine set in the
  one and called by the other's transput) fails with `F-scope` at the jump; the message names where that routine was
  set.
- A stack or a counter that a routine pushes before a call and pops after it is shared by every constituent that
  calls the routine, and they do not end in the order they began: keep such state with the constituent.

```algol68 program
BEGIN
  SEMA full = LEVEL 0, empty = LEVEL 1;
  INT slot := 0, sum := 0;
  PAR (
    FOR i TO 3 DO DOWN empty; slot := i * i; print (("put ", whole (slot, 0), newline)); UP full OD,
    TO 3 DO DOWN full; sum +:= slot; print (("took ", whole (slot, 0), newline)); UP empty OD
  );
  print ((whole (sum, 0), newline))
END
```
```output
put 1
took 1
put 4
took 4
put 9
took 9
14
```

```algol68 fails F-deadlock
BEGIN
  SEMA a = LEVEL 0, b = LEVEL 0;
  PAR (BEGIN DOWN a; UP b END, BEGIN DOWN b; UP a END)
END
```

```algol68 refused E-SYN-57
BEGIN INT n := 0; PAR (n := 1); SKIP END
```

## `DPAR`, `DPAR FOR` and `ASYNC`

- `DPAR (u1, u2, ...)`, two units at least, yields their values as a row or as a structure, by the mode its
  position requires, like a display; each unit is a task. `DPAR BEGIN u1, u2 END` is the same.
- `DPAR FOR i FROM a BY b TO c DO body OD` yields a row `[1 : n]` of the bodies' values, one for every turn the loop
  would make; `FROM` and `BY` are 1 unless given, a step of zero fails.
- `FUT M f = ASYNC (clause)` starts the clause as a task and yields its future; `AWAIT f` waits for the value and
  yields it, as often as it is asked. Any enclosed clause that yields an `M` may stand there without brackets of its
  own: `ASYNC IF c THEN a ELSE b FI`, `ASYNC CASE k IN ... ESAC`, `ASYNC BEGIN ... END`, a display, a `DPAR FOR`; a
  loop yields nothing and is refused. The condition belongs to the task: what it applies is captured, and where it
  fails, the future has failed. To choose before a task begins write `IF c THEN ASYNC (a) ELSE ASYNC (b) FI`.
  `ASYNC` needs a position that gives its mode, a declaration of the future:
  `AWAIT ASYNC (...)` is refused. The declarer after `FUT` is formal, as a parameter's
  is: `FUT STRING` is `FUT [] CHAR`, and `FUT [1 : 3] INT` is `E-SYN-55` wherever it stands.
- All three stand in strong positions only, never voided (`E-EFF-7`): they make a value, or nothing. An operand, the
  row in front of a subscript and a condition are no such positions: give the value a name first, or write a cast, as in
  `UPB [] INT (DPAR FOR i TO n DO i OD)`.
- A future that nobody gave a computation (`SKIP` in a `FUT` position, a `FUT` variable, field or element never
  assigned) is completed with an undefined value: it may be held, assigned and handed on, and `AWAIT` of it fails
  at once with `F-undefined-value` ("awaiting an undefined future"), as the call of a routine nobody assigned does.

```algol68 refused E-EFF-7
BEGIN DPAR (1, 2); SKIP END
```

```algol68 refused E-SYN-57
BEGIN [] INT one = DPAR (5); SKIP END
```

```algol68 refused E-SYN-28
BEGIN INT k = AWAIT ASYNC (2); SKIP END
```

```algol68 fails F-undefined-value
BEGIN
  FUT INT later;
  print ((whole (AWAIT later, 0), newline))
END
```

```algol68 program
BEGIN
  PURE PROC fib = (INT n) INT: (n < 2 | n | fib (n - 1) + fib (n - 2));
  [] INT pair = DPAR (fib (10), fib (12));
  [] INT squares = DPAR FOR i TO 5 DO i * i OD;
  FUT INT later = ASYNC (fib (15));
  INT here = fib (8);
  print ((whole (pair[1], 0), " ", whole (pair[2], 0), " ", whole (squares[5], 0), " ",
          whole (AWAIT later + here, 0), newline))
END
```
```output
55 144 25 631
```

A formal declarer, also behind `FUT` and in a `PURE PROC`, names the row without `FLEX`: these are one mode each pair.

The whole clause after `ASYNC` is the task's, its condition too:

```algol68 program
BEGIN
  PURE PROC fib = (INT n) INT: (n < 2 | n | fib (n - 1) + fib (n - 2));
  BOOL short := TRUE; INT n := 10;
  FUT INT f = ASYNC IF short THEN fib (n) ELSE fib (2 * n) FI;
  FUT [] INT both = ASYNC (n, fib (n));
  short := FALSE; n := 0;
  print ((whole (AWAIT f, 0), " ", whole ((AWAIT both)[2], 0), newline))
END
```
```output
55 55
```

```algol68 program
BEGIN
  PURE PROC (STRING) STRING twice = (STRING x) STRING: x + x;
  PURE PROC ([] CHAR) [] CHAR again = twice;
  FUT STRING text = ASYNC (twice ("ab"));
  FUT [] CHAR same = text;
  print ((again (AWAIT same), newline))
END
```
```output
abababab
```

What a body (a unit of `DPAR`, the body of a `DPAR FOR`, the clause of an `ASYNC`) may do:

- It sees what it applies from outside as *values*: a variable of the outside is its value at the moment the
  construct begins (the body has no name of it), and assigning to it is `E-EFF-1`. A variable assigned after the
  construct began does not change what a body sees. Inside, a body makes and changes what it declares itself.
- It calls only pure routines (`PURE PROC`, and the standard environment's mathematical and conversion routines):
  a routine variable or an unqualified routine of the outside is `E-CAP-1` or `E-EFF-4`. Another routine of the
  standard environment may not stand in a body even as a value, under a second name or handed to a routine
  (`PROC REAL g = random` is `E-EFF-4`, `newline` as a value `E-EFF-2`); a pure routine text keeps the same rules.
- In an `ASYNC` clause and a pure routine text it applies no mode of the outside whose bound is a routine: one that
  declares, loops, generates locally or holds a routine text (`E-EFF-100`). Declare the mode inside, or give the bound's
  value a name before the mode.
- It does no transput and names no `FILE` or channel, also not voided (`E-EFF-2`), no semaphore (`E-EFF-3`), no `PAR`
  (`E-EFF-5`), jumps to no label outside
  itself, `stop` and `fin` included (`E-CAP-3`; a pure routine text neither), and yields a value that holds no name
  and no unqualified routine (`E-EFF-6`).
- What it may hold and yield is *shareable*: plain values of every size, rows and structures and unions of them,
  `STRING`, `COMPL`, `PURE PROC` values, futures of such modes. `FILE`, `SEMA`, names and routine variables are not.
- A routine made inside a body over a value the body holds has the body's scope: it cannot be the body's result
  (`F-scope`). Yield the value worked out, or make the routine outside the body.

```algol68 refused E-EFF-1
BEGIN
  INT total := 0;
  [] INT parts = DPAR FOR i TO 3 DO total := i; i OD;
  SKIP
END
```

```algol68 refused E-EFF-2
BEGIN
  [] INT parts = DPAR (BEGIN print ("x"); 1 END, 2);
  SKIP
END
```

```algol68 refused E-EFF-4
BEGIN
  [] REAL draws = DPAR FOR i TO 3 DO PROC REAL g = random; g OD;
  SKIP
END
```

```algol68 refused E-EFF-100
BEGIN
  INT n = 3;
  MODE ROW = [1 : (INT k = n + 1; k)] INT;
  FUT INT length = ASYNC (ROW r; UPB r);
  print ((whole (AWAIT length, 0), newline))
END
```

```algol68 refused E-CAP-3
BEGIN
  [] INT r = DPAR FOR i TO 3 DO (i = 2 | GOTO out | i) OD;
out:
  SKIP
END
```

```algol68 refused E-CAP-3
BEGIN
  [] INT r = DPAR (BEGIN GOTO stop; 1 END, 2);
  SKIP
END
```

```algol68 program
BEGIN
  INT n := 10;
  FUT INT f = ASYNC (n * n);
  n := 0;
  print ((whole (AWAIT f, 0), " ", whole (n, 0), newline))
END
```
```output
100 0
```

Failures are deterministic: where bodies fail, the failure reported is that of the first of them by its index, on
every run and at every number of workers, with the path of the task (`main/DPAR FOR@prog.a68:3:20[2]`); a failure
inside an `ASYNC` is reported where it is awaited, and a future nobody awaits is dropped with its failure. A
future that nothing reaches any more (the routine that made it has returned, its variable holds another) is stopped
where the program collects (natively, in the session): it costs no worker for long. One the program still holds runs
on, awaited or not: drop what you will not await.

```algol68 fails F-division-by-zero
BEGIN
  [] INT quotients = DPAR FOR i FROM -1 TO 1 DO 6 OVER i OD;
  print ((whole (quotients[1], 0), newline))
END
```

A future is no helper for a parallel clause: with one worker it is not run before its `AWAIT`, and nothing another
task waits for can come from it. Only constituents of a `PAR` exchange things while they run.

## Pure routines

`PURE PROC f = (REAL x) REAL: ...` (and `PURE OP`) is a routine whose text the compiler checks: it applies no
variable of the outside (`E-PURE-1`, also under `SNAPSHOT`), calls only pure routines, and writes only what it
declares or what its parameters give it. Its parameters and result may be of any mode: it may receive a routine that is
no `PURE PROC`, hand it on and yield it, but not call it (`E-EFF-4`): not under a second name, not through a variable or
any other name, and not through a routine of its own. It calls the routines it can see it did not receive: its own
routine texts and identities of them (also chosen by a choice or a case clause, in parentheses or cast), values of a
`PURE` mode, standard routines, and the parameters of its own routines where it gives them only such routines. A
routine that a call yields is one of them only where the routine called is a routine text of its own whose every
yield is one: the yield is judged by that text, not by what the call gives it, so the yield of a pure routine given a
routine of its own is not, nor the yield of a parameter. A combinator that composes or curries the routines it
receives (a pure routine yielding `(INT x) INT: f (g (x))`) cannot be pure. A pure routine applies only
values that are there when it is made (`E-PURE-2`): declare what it uses before it. Take a snapshot of a variable
outside the text and apply the value: `INT saved = SNAPSHOT counter; PURE PROC peek = INT: saved`.

A routine text is pure wherever its place requires a `PURE PROC`: as an actual parameter, a source, a unit of a display,
a routine's result, and there also in parentheses, in a cast and as any part of a choice
(`PURE PROC (REAL) REAL f = (coarse | (REAL x) REAL: x | g)`). So does the name of a standard routine that a pure
routine may call, where the mode has exactly the routine's own parameters and result: `map_real (a, sqrt)`,
`[] PURE PROC (REAL) REAL fs = (sqrt, exp, ln)`. Nothing else becomes pure (`E-MODE-3`): not a second name
(`PROC (REAL) REAL s = sqrt`, then `s`), not `random` or a transput routine, not `whole` where a
`PURE PROC (INT, INT) STRING` is required, because `whole` takes a `NUMBER`, the union of all numbers: its mode is
`PURE PROC (NUMBER, INT) STRING`, and for integers alone write `(INT n, width) STRING: whole (n, width)`.
`PURE PROC f = sqrt` without the declarer is `E-MODE-3` too.

```algol68 program
ACCESS PARALLEL
BEGIN
  [] REAL roots = map_real ((1.0, 4.0, 9.0), sqrt);
  [] PURE PROC (REAL) REAL fs = (sqrt, exp, (REAL x) REAL: x + 1.0);
  [] REAL at_zero = DPAR FOR i TO 3 DO fs[i] (0.0) OD;
  print ((fixed (roots[3], 0, 1), " ", fixed (at_zero[2], 0, 1), " ", fixed (at_zero[3], 0, 1), newline))
END
```
```output
3.0 1.0 1.0
```

```algol68 refused E-MODE-3
BEGIN
  PURE PROC REAL q = random;
  SKIP
END
```

```algol68 refused E-PURE-1
BEGIN
  INT counter := 0;
  PURE PROC bad = INT: counter + 1;
  SKIP
END
```

```algol68 refused E-EFF-4
BEGIN
  PURE PROC apply = (PROC (INT) INT f, INT x) INT: f (x);
  SKIP
END
```

```algol68 refused E-EFF-4
BEGIN
  PURE PROC compose = (PROC (INT) INT f, g) PROC (INT) INT: (INT x) INT: f (g (x));
  SKIP
END
```

```algol68 program
BEGIN
  PURE PROC keep = (PROC (INT) INT f) PROC (INT) INT: f;
  PURE PROC twice = (INT x) INT: (PROC ap = (PROC (INT) INT g, INT y) INT: g (g (y)); ap ((INT z) INT: 2 * z, x));
  PROC (INT) INT triple = keep ((INT y) INT: 3 * y);
  print ((whole (triple (5), 0), " ", whole (twice (3), 0), newline))
END
```
```output
15 12
```

```algol68 refused E-PURE-2
BEGIN
  PURE PROC force = INT: AWAIT f;
  FUT INT f = ASYNC (force);
  SKIP
END
```

A C function that is a pure routine by the programmer's word is a hole marked `PURE`
(`PURE PROC (REAL) REAL c_floor = NEST PURE C "floor"`, `reference/foreign.md`); it may be called in bodies.

## Bodies that are fast

- A body that only subscripts a row variable of the outside (`a[i]`, `x OF recs[i]`, `m[i, j]`) reads the
  variable's own elements. A body that hands the row to a routine, trims it, or names it in an `ASYNC` clause or a
  routine text gets a copy of the whole row; take bounds outside (`INT n = UPB a`), and the loop's own `TO UPB a` is
  outside already.
- A pure routine over a row that only subscripts its parameter, asks `LWB`, `UPB` or `ELEMS` of it, or hands it on
  to such a routine reads the caller's row variable in place; one that yields the row, trims it, or names it in an
  `ASYNC` clause or a routine text inside gets a copy at every call. At the call keep the other actual parameters to
  identifiers, denotations and routine texts (`total (a, 1, n)`, not `total (a, 1, UPB a)`: take the bound first;
  `map_real (a, (REAL x) REAL: x * k)` reads `a` in place), and call the routine by the name it was declared with.
- The routine a parallel loop calls for every element, or that a map or a reduction of the library is given
  (`map_real (a, f)`, `reduce_real (a, f, 0.0)`), costs what its operations cost written in place when `--opt`
  knows it: declare it as a short pure routine with its text (`PURE PROC f = (REAL x) REAL: x * 2.0 + 1.0`), let its
  text need nothing of the routine it stands in, keep it to one formula without declarations of its own, give it by
  its name, and declare it before the loop. A routine variable, a second name for a routine (`PROC g = f`), a text
  over local values and a long routine stay calls.
- A `DPAR FOR` measures its first iterations and cuts the rest into chunks by what they cost: a short loop makes no
  tasks at all, and a chunk whose iterations turn out dearer is split again while a worker has nothing to do. What lies
  behind an iteration that takes long is begun by other workers meanwhile, so a loop of a few long iterations is as
  parallel as one of many. A library routine over a long row is a loop over a piece of the index range given to a kernel that decides how to
  cut it (`KERNELS`, `reference/modules.md`), not a routine call for every element.
- A sum of reals over a tree depends on the tree's shape: the library's reductions fix the tree by the number of
  elements alone, so the bits of a result do not depend on the workers. A test that the bits are right needs values
  that tell (a value of another magnitude among small whole numbers).
- Timing with workers: compare within one run of one table, at 1, 4 and 16 workers, and at the short ends (one,
  two, four elements) as well as the long ones.
