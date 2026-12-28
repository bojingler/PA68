# Modules, access clauses and the library

The module facility is Lindsey and Boom's (ALGOL Bulletin 43), restated with PA/68's additions marked in
`spec/modules.md` (its section 10 says what is not built yet, section 8 has the codes `E-MOD-n`).
`doc/libraries.md` describes the library modules. Not provided: Lindsey and Boom's holes for ALGOL 68 text and
egg packets (`EGG` is an ordinary bold word). Not built yet: a module map.

## A module and the clause that accesses it

```algol68 program
BEGIN
  MODULE Counter = DEF
    INT n := 0;
    PUB PROC bump = INT: n +:= 1
  FED;
  ACCESS Counter BEGIN bump; bump; print ((whole (bump, 0), newline)) END
END
```
```output
3
```

- `MODULE M = DEF prelude POSTLUDE postlude FED` (the postlude may be left out). What the prelude declares is seen
  outside only where it is marked `PUB`, and one `PUB` covers one declaration: `PUB INT a = 1, INT b = 2`
  publicizes `a` alone, `PUB INT a = 1, b = 2` both. `PUB` belongs to what a prelude declares directly (`E-MOD-7`
  elsewhere). A postlude is units separated by semicolons, no series: a declaration it needs goes into a clause of
  its own (`POSTLUDE (INT k = 3; print (k))`), and units side by side are enclosed (`POSTLUDE (a, b)`); `E-MOD-6`
  otherwise. Neither a prelude nor a postlude defines a label or holds an `EXIT` of its own (`E-SYN-54`, Foundation
  §4.10): what jumps goes into a closed clause of its own, whose labels are the Report's (below).
- `ACCESS A, B clause` invokes `A`, then `B`, and before each the modules its own text accesses that are not invoked
  yet; when the clause has yielded, the modules are revoked in the inverse order and their postludes elaborated. A
  module declared in a range is made where its declaration stands: a clause that comes to a call of it before that
  fails there (`F-undefined-value`), behind the preludes of the modules invoked before it.
  What a postlude prints comes before the value of the clause is used (below).
- A module names what it uses in its own head: `MODULE M = ACCESS A DEF ... FED`. That is the module's own affair:
  an accessor of `M` sees nothing of `A` unless the head says `ACCESS PUB A`.
- A module is a declaration like any other: in a program, a routine, a loop, another module's prelude. It is seen
  in the whole range that declares it and its text uses what the ranges around it declare (a module in a routine
  reads the routine's parameters). A serial clause cannot end with a module declaration: write a unit behind it.
- Ranges are the Report's, for modules too: what an enquiry clause declares is seen in the parts of its choice,
  what a `WHILE` part declares in the `DO` part, what a prelude declares in the postlude.
- Names of modules are bold words: no reserved words (`NEST`, `PURE`, `LONG`, `FI` ...), and in one range a bold
  word is a module, a mode or an operator, one of them. A mode, an operator or a priority declared in a range hides
  a module of that word around it (`E-MOD-19`), and so does one that an access clause around reveals.
- The standard environment is no module: `ACCESS STANDARD` is `E-MOD-18`; what it declares is seen everywhere.

The tail of a prelude that jumps stands in a clause of its own:

```algol68 program
BEGIN
  MODULE Table = DEF
    PUB INT size = 3;
    PUB [1 : size] INT squares;
    BEGIN
      INT i := 0;
    next:
      i +:= 1;
      squares[i] := i * i;
      (i < size | GOTO next)
    END
  FED;
  ACCESS Table (print ((whole (squares[size], 0), newline)))
END
```
```output
9
```

Without the clause the label stands in the prelude itself:

```algol68 refused E-SYN-54
BEGIN
  MODULE Table = DEF
    PUB INT size = 3;
    PUB [1 : size] INT squares;
    INT i := 0;
  next:
    i +:= 1;
    squares[i] := i * i;
    (i < size | GOTO next)
  FED;
  ACCESS Table (print ((whole (squares[size], 0), newline)))
END
```

```algol68 refused E-ID-2
BEGIN
  MODULE Pair = DEF PUB INT a = 1, INT b = 2 FED;
  ACCESS Pair (print ((whole (a + b, 0), newline)))
END
```

```algol68 refused E-MOD-19
BEGIN
  MODULE Shapes = DEF PUB REAL unit = 1.0 FED;
  BEGIN
    MODE Shapes = INT;
    ACCESS Shapes (print ((unit, newline)))
  END
END
```

```algol68 refused E-ID-2
BEGIN
  MODULE A = DEF PUB INT x = 1 FED;
  MODULE B = ACCESS A DEF PUB INT y = x + 1 FED;
  ACCESS B (print ((whole (x + y, 0), newline)))
END
```

With `PUB INT a = 1, b = 2` the first is accepted, with `MODULE B = ACCESS PUB A DEF ...` the second. `PUB`
outside a module's prelude publicizes nothing:

```algol68 refused E-MOD-7
BEGIN PUB INT x = 1; SKIP END
```

A postlude comes before the use of the clause's value:

```algol68 program
BEGIN
  MODULE M = DEF PUB INT v = 7 POSTLUDE print (("postlude", newline)) FED;
  print ((whole (ACCESS M (v), 0), newline))
END
```
```output
postlude
7
```

## Where an access clause stands

An access clause invokes wherever it stands: in a routine at every call, in a loop at every turn, and each
invocation has storage of its own. State that is to last belongs to a module accessed around the whole program,
which is also the cheap form: its storage is laid out once and its routines are called directly.

```algol68 program
BEGIN
  MODULE Counter = DEF INT n := 0; PUB PROC bump = INT: n +:= 1 FED;
  PROC twice = INT: ACCESS Counter (bump; bump);
  print ((whole (twice, 0), " ", whole (twice, 0), newline))
END
```
```output
2 2
```

- A name or a routine of an invoked module cannot be the yield of the access clause (`F-scope`); a value can.
- Of the modules one clause names, each is invoked after those before it and revoked before them, and a module is
  newer than the modules its head accesses. A routine or a name of the newer one must not be kept by a variable of
  the older one (`F-scope`); the other way round is fine. What a clause hands to a module it has invoked lives as
  long as the clause where it is the name of a local of the clause or a routine text over one: do not let the
  module keep that for its postlude. A routine text over what the modules declare (and what is older than the
  clause) lives as long as the newest of those invocations, and the module may keep it.
- Inside an access clause that has a module invoked, further access clauses of that module invoke nothing again.
- Not built yet: an access clause that invokes in the text of a constituent of a parallel clause, or directly in a
  format text or a bound (`E-MOD-14`): put the clause around that, or into a routine called there.

## Postludes and the ends of a program

A jump out of an access clause, a jump to `stop` and a failure elaborate no postlude. A jump to the label `fin`
(anywhere) elaborates the postludes of the modules invoked and stops the program (an extension of PA/68); the
pragmat `PR stop: revoke PR` in the program makes `stop` do the same. The program has ended when the postludes run:
an event routine of the program that a postlude's transput would call fails with `F-scope`, so does a jump back into
the program, and the other constituents of a parallel clause do not run again.

```algol68 program
BEGIN
  MODULE Log = DEF
    PUB INT lines := 0
  POSTLUDE
    print ((whole (lines, 0), " lines", newline))
  FED;
  ACCESS Log BEGIN
    lines +:= 2;
    print (("working", newline));
    GOTO fin;
    print (("not reached", newline))
  END
END
```
```output
working
2 lines
```

```algol68 program
PR stop: revoke PR
BEGIN
  MODULE Log = DEF PUB INT lines := 0 POSTLUDE print ((whole (lines, 0), " lines", newline)) FED;
  ACCESS Log BEGIN lines +:= 1; GOTO stop END
END
```
```output
1 lines
```

## A module in a file of its own

A module that a program accesses and no unit given defines is looked for by its name: the module `Shapes` is the
file `shapes.a68` (or `shapes.a68.md`), the indicant in small letters, that defines it, the first in the working
directory, the program's directory, the directories of `-I DIR` (also written `-L`) in their order, those of the
environment variable `PA68_LIB` (separated by colons), and the library beside the standard prelude (`rt/lib`). A
file of that name that defines something else is passed over. A module nobody defines is `E-MOD-2`, which lists the
directories searched; modules that access each other in a circle are `E-MOD-8`.

```algol68 refused E-MOD-2
ACCESS Nowhere BEGIN SKIP END
```

```algol68 module shapes.a68
COMMENT the area of a few figures COMMENT
MODULE Shapes =
DEF
  PUB MODE Figure = UNION (Circle, Square);
  PUB MODE Circle = STRUCT (REAL radius);
  PUB MODE Square = STRUCT (REAL side);
  PUB PROC circle = (REAL r) Figure: BEGIN Circle c; radius OF c := r; c END;
  PUB PROC square = (REAL s) Figure: BEGIN Square q; side OF q := s; q END;
  PUB PROC area = (Figure f) REAL:
    CASE f IN
      (Circle c): pi * radius OF c ** 2,
      (Square q): side OF q ** 2
    ESAC
FED
```

```algol68 program figures.a68
ACCESS Shapes
BEGIN
  [] Figure all = (circle (1.0), square (2.0));
  REAL total := 0.0;
  FOR i TO UPB all DO total +:= area (all[i]) OD;
  print ((fixed (total, 0, 4), newline))
END
```
```output
7.1416
```

```sh run
mkdir -p lib && mv shapes.a68 lib/
"$PA68"/pa68nc -I lib figures.a68 -o figures && ./figures
```
```output
7.1416
```

A module in a file of its own may be compiled by itself: `pa68nc -c` writes its object and its interface
(`scale.pa68i`). A program compiled where the interface is found takes it in place of the source, and the wrapper
links the object; the program runs as fast as one compiled whole, and its access clause invokes the module once.
What is not built yet for such modules is in `spec/modules.md`, section 10.

`pa68nc --pa68-record scale.o` shows under what an object, an interface or a program was made: the checks, the engine,
whether the optimiser has run. A program answers `./prog --pa68-record` itself, for each of its units. Where the checks
of the units differ, the last line says so. That is the first thing to look at when a module fails a check, or misses one,
in one program and not in another.

```algol68 module scale.a68
MODULE Scale =
DEF
  PUB PROC twice = (INT x) INT: 2 * x
FED
```

```algol68 program use_scale.a68
ACCESS Scale BEGIN print ((whole (twice (21), 0), newline)) END
```
```output
42
```

```sh run
"$PA68"/pa68nc -c scale.a68 -o scale.o
mkdir -p src && mv scale.a68 src/
"$PA68"/pa68nc use_scale.a68 -o use_scale && ./use_scale
```
```output
42
```

A module may also be given as a prelude (`--prelude lib/shapes.a68`); what is given is not looked for. Given or
found, it is seen through access clauses alone. In a session of `pa68i` a module is elaborated when an input first
accesses it and stays for the session; a module cannot be declared at the prompt (`E-MOD-15`).

## A module that publicizes modules

`PUB MODULE Counter = DEF ... FED` in the prelude of `Shop`: whoever accesses `Shop` may write `ACCESS Counter
(...)`, and every such clause makes a new `Counter` inside the `Shop` it stands in, so the state of the part starts
afresh while the state of the whole is shared. What `Counter` publicizes comes with an access of `Counter`, not of
`Shop`. In `ACCESS A, B (...)` both names are looked up outside the clause; in the chain `ACCESS A ACCESS B (...)`
the second stands inside the first, so `B` may be a module that `A` publicizes.

```algol68 program
BEGIN
  MODULE Shop = DEF
    PUB INT till := 0;
    PUB MODULE Basket = DEF
      INT items := 0;
      PUB PROC buy = (INT price) INT: BEGIN till +:= price; items +:= 1 END
    FED
  FED;
  ACCESS Shop BEGIN
    ACCESS Basket (buy (3); buy (4));
    ACCESS Basket (print ((whole (buy (5), 0), newline)));
    print ((whole (till, 0), newline))
  END
END
```
```output
1
12
```

## The library

Every module of `rt/lib` is found by its name (no switch needed), and what it exports is pure, so it may be used in
deterministic bodies (but those of `CTEXTS`; `c_text_in` may). The chapters of `doc/libraries.md` list
every routine with what it yields.

| Module | What it has |
|---|---|
| `ROWS` | elementwise `+ - * /`, `ABS`, `WIDEN`, `ENTIER`, `ROUND` on rows of `REAL` and `INT`, with scalars broadcast |
| `PARALLEL` | `map_real`, `map_int`, `map_real_int`; `reduce_real`, `reduce_int` (a balanced tree fixed by the number of elements: the same bits on every engine at every number of workers), `sum_real`, `sum_int`, and the operations `real_plus`, `real_larger`, `int_plus`, ...; `scan_real`, `prefix_sums_real`; `sort_real`, `sort_int` (stable) |
| `RANDOM` | a seeded generator (xorshift64*) whose state is a value; every integer makes a good seed: `seed_of`, `next_seed`, `random_value`, `draw`, `random_row`, `nth_seed` |
| `KERNELS` | `first_where`, `last_where`, `count_where`, `places_where` over a range of indices with a routine for a piece of it; `leaf_of`. It serves the other modules: its names may change in a later release |
| `TEXTS` | `find_char`, `find_text`, `find_in_set`, `count_char`, `count_text`, `compare`, `first_difference`, their `last` forms; `split`, `split_text`, `lines`, `words`, `join`, `replace_char`, `replace_text`, `translate`, `places_of_char`, `places_of_text` |
| `CHARS` | `is_alpha`, `is_digit`, `is_space`, ... for every code point of Unicode; `to_upper`, `to_lower`; `upper_text`, `lower_text` of a text (the full case mapping) |
| `ENCODINGS` | UTF-8: `utf8_of`, `utf8_length`, `text_of_utf8` (ill-formed bytes become U+FFFD), `count_utf8_characters`, `is_utf8`, `ill_formed_utf8_at` |
| `CTEXTS` | texts as a C function takes and gives them: `c_string`, `c_text_at`, `c_bytes_at`, `c_text_in`; the error number behind a call: `c_errno`, `clear_c_errno`, `c_error_text` (`reference/foreign.md`) |

Without the access clause, what a module of the library publicizes is not declared, and the message names the
module: `identifier islower is not declared; the library module CHARS publicizes it (ACCESS CHARS)` (also for a mode
indication, `RANDOM`'s `Seed`). The hint only says where the declaration is; write the access clause.

```algol68 refused E-ID-2
BEGIN print ((is_lower ("a"), newline)) END
```

Declare the names of your own inside the access clause, and access modules of your own inside the library's. What the
library publicizes hides a declaration outside the clause and one of a module accessed around it, without an error where
the modes fit, and a later release may add names to a module. The compiler warns (`W-hidden`) at the first use in each
clause, for identifiers, modes and operators:

```algol68 warns W-hidden
BEGIN
  MODULE Mine = DEF PUB PROC lines = ([] CHAR s) INT: 100; SKIP FED;
  PROC compare = ([] CHAR a, b) INT: 42;
  ACCESS TEXTS (print ((whole (compare ("a", "a"), 0), newline)));
  ACCESS Mine ACCESS TEXTS (print ((whole (UPB lines ("a"), 0), newline)))
END
```
```output
0
1
```

```algol68 program
ACCESS TEXTS
BEGIN
  MODULE Mine = DEF PUB PROC lines = ([] CHAR s) INT: 100; SKIP FED;
  PROC compare = ([] CHAR a, b) INT: 42;
  print ((whole (compare ("a", "a"), 0), newline));
  ACCESS Mine (print ((whole (lines ("a"), 0), newline)))
END
```
```output
42
100
```

`ACCESS Mine, TEXTS` with one name in both is refused (`E-MOD-3`), also where nobody uses it. The names that are there
keep their modes and their meaning, but for those of `KERNELS`.

A module of your own that is a library: a number that only tunes a routine (the length from which it makes
tasks) is not `PUB`, since a public name of a module takes the place of the same name declared outside the access
clause in every program that accesses the module; say in a comment the least value below which the routine is
wrong rather than slow, and run the tests once with that value.

An index that a search yields is an index of the text given, in its bounds; `LWB s - 1` says there is none (0 for a
text from one on). A result row has its bounds from one on.

```algol68 program
ACCESS TEXTS, CHARS, PARALLEL
BEGIN
  STRING line = "the quick brown fox";
  [] STRING parts = words (line);
  print ((whole (UPB parts, 0), " ", whole (find_text (line, "brown"), 0), " ", whole (find_char (line, "z"), 0), newline));
  print ((join (parts, "-"), " ", upper_text (parts[2]), newline));
  [] INT sorted = sort_int ((5, 3, 9, 1));
  PURE PROC twice = (REAL x) REAL: 2.0 * x;
  print ((whole (sorted[1], 0), whole (sorted[4], 0), " ", fixed (sum_real (map_real ((1.0, 2.0, 3.5), twice)), 0, 1), newline))
END
```
```output
4 11 0
the-quick-brown-fox QUICK
19 13.0
```

A long text or row is searched and cut by every worker; a short one where the call stands. A text taken from a
variable is copied for the call: who searches one long text many times holds it as a value once
(`[] CHAR t = text`) and passes that. The Report's generators are there for every size: `random`, `long_random`,
`short_next_random (a)`, `long_last_random := LONG 7`. `random` and `last_random` keep shared state and cannot stand
in a deterministic body; `next_random` of an integer that the body declares can, and so can `RANDOM`'s generator.
