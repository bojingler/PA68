# Purity of the standard environment

Which routines and operators of the standard environment a deterministic body or a pure routine text may apply. A
deterministic body is a unit of `DPAR`, the body of a `DPAR FOR` or an `ASYNC` clause.

## In short

| What | In a body or a pure routine text |
|---|---|
| mathematical functions, `whole`, `fixed`, `float`, the other conversions, packing | yes |
| every operator, but for those of `SEMA` | yes |
| `assert` | yes |
| `L next random`, of a name of the body's own | yes |
| `L random`, `L last random` | no: they share one state |
| operators of `SEMA` | no |
| transput, and what the prelude for GNU Algol 68 has for files and the process | no |

A body that needs random numbers takes a generator of its own:
[the module `RANDOM`](libraries.md#random-random-numbers-from-a-seed).

An application that is not allowed is `E-EFF-2`, `E-EFF-3` or `E-EFF-4` ([diagnostics.md](diagnostics.md)).

## A routine handed over by its name

The name of a routine that is allowed stands where a `PURE PROC` is required, with exactly the routine's own parameters and
result: `map_real (a, sqrt)`. Any other is [`E-MODE-3`](diagnostics/syntax.md#e-mode-3) there.

This holds for the routines of the tables. An operator has no name to hand over: write a routine text that applies it.

## What the tables do not judge

They are about the standard environment alone, the units that define `STANDARD`, `GA68` and `JIT`. A body applies
their routines and operators without a capture.

### Declarations of modules

A module of the library or of your own is treated as your program is:

| What the text applies | Rule |
|---|---|
| a routine or an operator of a module | its mode must be pure: `E-EFF-4`, `E-CAP-4` |
| a variable of a module, in a pure routine text | refused: `E-PURE-1` |
| a variable of a module, in a deterministic body | the body has its value from the start on; `E-EFF-1` where the name is needed |

### Bounds of a mode

A declarer elaborates the bounds of the modes that it names (RR 4.6.2). So where a generator or a variable declaration
of a body names a mode declared outside, its bounds come under the rules of the body.

| What the bound has | What happens |
|---|---|
| calls and operators | checked as the body's own |
| a value | captured by the body |
| a variable | `E-PURE-1` in a pure routine text, `E-EFF-1` in a deterministic body |
| a declaration, a loop, a local generator, a routine text, or its own mode again | refused in an `ASYNC` clause and in a pure routine text: `E-EFF-100` |

## How to read the tables

`L` stands for a size, the same at every place of a line: nothing, or some `SHORT`s or `LONG`s. In a name it is
written small, as in `long_sqrt`.

`LONG L` is the next longer size, also where `L` is some `SHORT`s: `LENG` of a `SHORT INT` is an `INT`.

The column of sizes says from which to which size of `L` there is such a declaration. A dash is a line without `L`.

Operators of the same mode stand in one line.

You may write blanks in a name in the place of underscores.

### The unions in the tables

`NUMBER` is the union of the integers and the reals of every size, which `whole`, `fixed` and `float` take. A program may
write it, as in `PURE PROC (NUMBER, INT) STRING text = whole`.

`SIMPLOUT` and `SIMPLIN` are the values that are written and the names that are read into. The Report hides them (RR
10.3.2.2.a, b), and so does PA/68: a program that wants one declares it.

## The standard prelude

### Routines that are not allowed

| Name | Mode | Sizes | Why |
|---|---|---|---|
| `L_random` | `L REAL` | `SHORT SHORT SHORT` to `LONG LONG` | shared read / write: the generator's state (RR 10.5.1) |
| `estab_possible` | `(CHANNEL chan) BOOL` | - | transput |
| `standconv` | `(CHANNEL chan) PROC (REF Pa68Book) Pa68Conv` | - | transput |
| `get_possible` | `(REF FILE f) BOOL` | - | transput |
| `put_possible` | `(REF FILE f) BOOL` | - | transput |
| `bin_possible` | `(REF FILE f) BOOL` | - | transput |
| `compressible` | `(REF FILE f) BOOL` | - | transput |
| `reset_possible` | `(REF FILE f) BOOL` | - | transput |
| `set_possible` | `(REF FILE f) BOOL` | - | transput |
| `reidf_possible` | `(REF FILE f) BOOL` | - | transput |
| `chan` | `(REF FILE f) CHANNEL` | - | transput |
| `make_term` | `(REF FILE f, STRING t) VOID` | - | transput |
| `on_logical_file_end` | `(REF FILE f, PROC (REF FILE) BOOL p) VOID` | - | transput |
| `on_physical_file_end` | `(REF FILE f, PROC (REF FILE) BOOL p) VOID` | - | transput |
| `on_page_end` | `(REF FILE f, PROC (REF FILE) BOOL p) VOID` | - | transput |
| `on_line_end` | `(REF FILE f, PROC (REF FILE) BOOL p) VOID` | - | transput |
| `on_format_end` | `(REF FILE f, PROC (REF FILE) BOOL p) VOID` | - | transput |
| `on_value_error` | `(REF FILE f, PROC (REF FILE) BOOL p) VOID` | - | transput |
| `on_char_error` | `(REF FILE f, PROC (REF FILE, REF CHAR) BOOL p) VOID` | - | transput |
| `reidf` | `(REF FILE f, STRING idf) VOID` | - | transput |
| `make_conv` | `(REF FILE f, PROC (REF Pa68Book) Pa68Conv c) VOID` | - | transput |
| `establish` | `(REF FILE f, STRING idf, CHANNEL chan, INT p, INT l, INT c) INT` | - | transput |
| `create` | `(REF FILE f, CHANNEL chan) INT` | - | transput |
| `open` | `(REF FILE f, STRING idf, CHANNEL chan) INT` | - | transput |
| `associate` | `(REF FILE f, UNION (REF [] [] [] CHAR, REF [] [] CHAR, REF [] CHAR, REF STRING) text) VOID` | - | transput |
| `close` | `(REF FILE f) VOID` | - | transput |
| `lock` | `(REF FILE f) VOID` | - | transput |
| `scratch` | `(REF FILE f) VOID` | - | transput |
| `flush` | `(REF FILE f) VOID` | - | transput |
| `char_number` | `(REF FILE f) INT` | - | transput |
| `line_number` | `(REF FILE f) INT` | - | transput |
| `page_number` | `(REF FILE f) INT` | - | transput |
| `space` | `(REF FILE f) VOID` | - | transput |
| `backspace` | `(REF FILE f) VOID` | - | transput |
| `newline` | `(REF FILE f) VOID` | - | transput |
| `newpage` | `(REF FILE f) VOID` | - | transput |
| `set` | `(REF FILE f, INT p, INT l, INT c) VOID` | - | transput |
| `reset` | `(REF FILE f) VOID` | - | transput |
| `set_char_number` | `(REF FILE f, INT c) VOID` | - | transput |
| `put` | `(REF FILE f, [] SIMPLOUT x) VOID` | - | transput |
| `print` | `([] SIMPLOUT x) VOID` | - | transput |
| `write` | `([] SIMPLOUT x) VOID` | - | transput |
| `get` | `(REF FILE f, [] SIMPLIN x) VOID` | - | transput |
| `read` | `([] SIMPLIN x) VOID` | - | transput |
| `putf` | `(REF FILE f, [] UNION (SIMPLOUT, FORMAT) x) VOID` | - | transput |
| `printf` | `([] UNION (SIMPLOUT, FORMAT) x) VOID` | - | transput |
| `writef` | `([] UNION (SIMPLOUT, FORMAT) x) VOID` | - | transput |
| `getf` | `(REF FILE f, [] UNION (SIMPLIN, FORMAT) x) VOID` | - | transput |
| `readf` | `([] UNION (SIMPLIN, FORMAT) x) VOID` | - | transput |
| `put_bin` | `(REF FILE f, [] SIMPLOUT x) VOID` | - | transput |
| `get_bin` | `(REF FILE f, [] SIMPLIN x) VOID` | - | transput |
| `write_bin` | `([] SIMPLOUT x) VOID` | - | transput |
| `read_bin` | `([] SIMPLIN x) VOID` | - | transput |

### Operators that are not allowed

All of them: synchronization (RR 10.2.4).

| Name | Mode | Sizes |
|---|---|---|
| `LEVEL` | `(INT a) SEMA` | - |
| `LEVEL` | `(SEMA s) INT` | - |
| `UP` | `(SEMA s) VOID` | - |
| `DOWN` | `(SEMA s) VOID` | - |

### Routines that are allowed

| Name | Mode | Sizes | Why |
|---|---|---|---|
| `L_bits_pack` | `([] BOOL a) L BITS` | `SHORT SHORT SHORT` to `LONG LONG` | packing (RR 10.2.3.8) |
| `L_sqrt` | `(L REAL x) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` | mathematical function (RR 10.2.3.12) |
| `L_exp` | `(L REAL x) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` | mathematical function |
| `L_ln` | `(L REAL x) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` | mathematical function |
| `L_cos` | `(L REAL x) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` | mathematical function |
| `L_arccos` | `(L REAL x) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` | mathematical function |
| `L_sin` | `(L REAL x) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` | mathematical function |
| `L_arcsin` | `(L REAL x) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` | mathematical function |
| `L_tan` | `(L REAL x) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` | mathematical function |
| `L_arctan` | `(L REAL x) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` | mathematical function |
| `L_next_random` | `(REF L INT a) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` | the step of the generator (RR 10.2.3.12.k: its REF INT is the caller's name) |
| `L_bytes_pack` | `(STRING a) L BYTES` | `SHORT SHORT` to `LONG LONG` | packing |
| `whole` | `(NUMBER v, INT width) STRING` | - | conversion (RR 10.3.2.1) |
| `fixed` | `(NUMBER v, INT width, after) STRING` | - | conversion |
| `float` | `(NUMBER v, INT width, after, exp) STRING` | - | conversion |
| `char_in_string` | `(CHAR c, REF INT i, STRING s) BOOL` | - | conversion (its REF INT is a private name) |
| `string_in_string` | `(STRING s, REF INT i, STRING t) BOOL` | - | conversion |
| `assert` | `(BOOL condition) VOID` | - | failure only |

### Operators that are allowed

All of them: arithmetic, comparison or combined assignation (RR 10.2.3).

#### On integers

| Name | Mode | Sizes |
|---|---|---|
| `+`, `-`, `*`, `%`, `%*`, `OVER`, `MOD` | `(L INT a, b) L INT` | `SHORT SHORT SHORT` to `LONG LONG` |
| `/` | `(L INT a, b) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `**`, `^`, `UP` | `(L INT a, INT b) L INT` | `SHORT SHORT SHORT` to `LONG LONG` |
| `=`, `/=`, `<`, `<=`, `>`, `>=`, `EQ`, `NE`, `LT`, `LE`, `GT`, `GE` | `(L INT a, b) BOOL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `-`, `+`, `ABS` | `(L INT a) L INT` | `SHORT SHORT SHORT` to `LONG LONG` |
| `SIGN` | `(L INT a) INT` | `SHORT SHORT SHORT` to `LONG LONG` |
| `ODD` | `(L INT a) BOOL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `BIN` | `(L INT a) L BITS` | `SHORT SHORT SHORT` to `LONG LONG` |
| `+:=`, `-:=`, `*:=`, `%:=`, `%*:=`, `PLUSAB`, `MINUSAB`, `TIMESAB`, `OVERAB`, `MODAB` | `(REF L INT a, L INT b) REF L INT` | `SHORT SHORT SHORT` to `LONG LONG` |
| `LENG` | `(L INT a) LONG L INT` | `SHORT SHORT SHORT` to `LONG` |
| `SHORTEN` | `(LONG L INT a) L INT` | `SHORT SHORT SHORT` to `LONG` |
| `I`, `+*` | `(L INT a, b) L COMPL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `REPR` | `(INT a) CHAR` | - |

#### On reals

| Name | Mode | Sizes |
|---|---|---|
| `+`, `-`, `*`, `/`, `**`, `^` | `(L REAL a, b) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `=`, `/=`, `<`, `<=`, `>`, `>=`, `EQ`, `NE`, `LT`, `LE`, `GT`, `GE` | `(L REAL a, b) BOOL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `-`, `+`, `ABS` | `(L REAL a) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `SIGN` | `(L REAL a) INT` | `SHORT SHORT SHORT` to `LONG LONG` |
| `ENTIER`, `ROUND` | `(L REAL a) L INT` | `SHORT SHORT SHORT` to `LONG LONG` |
| `+:=`, `-:=`, `*:=`, `/:=`, `PLUSAB`, `MINUSAB`, `TIMESAB`, `DIVAB` | `(REF L REAL a, L REAL b) REF L REAL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `LENG` | `(L REAL a) LONG L REAL` | `SHORT SHORT SHORT` to `LONG` |
| `SHORTEN` | `(LONG L REAL a) L REAL` | `SHORT SHORT SHORT` to `LONG` |
| `I`, `+*` | `(L REAL a, b) L COMPL` | `SHORT SHORT SHORT` to `LONG LONG` |

#### On an integer and a real

| Name | Mode | Sizes |
|---|---|---|
| `**`, `^`, `UP` | `(L REAL a, INT b) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `+`, `-`, `*`, `/` | `(L INT a, L REAL b) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `+`, `-`, `*`, `/` | `(L REAL a, L INT b) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `=`, `/=`, `<`, `<=`, `>`, `>=`, `EQ`, `NE`, `LT`, `LE`, `GT`, `GE` | `(L INT a, L REAL b) BOOL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `=`, `/=`, `<`, `<=`, `>`, `>=`, `EQ`, `NE`, `LT`, `LE`, `GT`, `GE` | `(L REAL a, L INT b) BOOL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `+:=`, `-:=`, `*:=`, `/:=`, `PLUSAB`, `MINUSAB`, `TIMESAB`, `DIVAB` | `(REF L REAL a, L INT b) REF L REAL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `I`, `+*` | `(L REAL a, L INT b) L COMPL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `I`, `+*` | `(L INT a, L REAL b) L COMPL` | `SHORT SHORT SHORT` to `LONG LONG` |

#### On complex numbers

| Name | Mode | Sizes |
|---|---|---|
| `+`, `-`, `*`, `/` | `(L COMPL a, b) L COMPL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `=`, `/=`, `EQ`, `NE` | `(L COMPL a, b) BOOL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `-`, `+`, `CONJ` | `(L COMPL a) L COMPL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `ABS`, `RE`, `IM`, `ARG` | `(L COMPL a) L REAL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `**`, `UP`, `^` | `(L COMPL a, INT b) L COMPL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `+`, `-`, `*`, `/` | `(L COMPL a, L REAL b) L COMPL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `+`, `-`, `*`, `/` | `(L REAL a, L COMPL b) L COMPL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `+`, `-`, `*`, `/` | `(L COMPL a, L INT b) L COMPL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `+`, `-`, `*`, `/` | `(L INT a, L COMPL b) L COMPL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `=`, `/=`, `EQ`, `NE` | `(L COMPL a, L REAL b) BOOL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `=`, `/=`, `EQ`, `NE` | `(L REAL a, L COMPL b) BOOL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `=`, `/=`, `EQ`, `NE` | `(L COMPL a, L INT b) BOOL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `=`, `/=`, `EQ`, `NE` | `(L INT a, L COMPL b) BOOL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `+:=`, `-:=`, `*:=`, `/:=`, `PLUSAB`, `MINUSAB`, `TIMESAB`, `DIVAB` | `(REF L COMPL a, L REAL b) REF L COMPL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `+:=`, `-:=`, `*:=`, `/:=`, `PLUSAB`, `MINUSAB`, `TIMESAB`, `DIVAB` | `(REF L COMPL a, L INT b) REF L COMPL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `+:=`, `-:=`, `*:=`, `/:=`, `PLUSAB`, `MINUSAB`, `TIMESAB`, `DIVAB` | `(REF L COMPL a, L COMPL b) REF L COMPL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `LENG` | `(L COMPL a) LONG L COMPL` | `SHORT SHORT SHORT` to `LONG` |
| `SHORTEN` | `(LONG L COMPL a) L COMPL` | `SHORT SHORT SHORT` to `LONG` |

#### On bits

| Name | Mode | Sizes |
|---|---|---|
| `AND`, `OR`, `XOR`, `&` | `(L BITS a, b) L BITS` | `SHORT SHORT SHORT` to `LONG LONG` |
| `^`, `SHL`, `SHR`, `UP`, `DOWN` | `(L BITS a, INT n) L BITS` | `SHORT SHORT SHORT` to `LONG LONG` |
| `NOT`, `~` | `(L BITS a) L BITS` | `SHORT SHORT SHORT` to `LONG LONG` |
| `=`, `/=`, `<=`, `>=`, `EQ`, `NE`, `LE`, `GE` | `(L BITS a, b) BOOL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `ABS` | `(L BITS a) L INT` | `SHORT SHORT SHORT` to `LONG LONG` |
| `ELEM` | `(INT n, L BITS a) BOOL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `LENG` | `(L BITS a) LONG L BITS` | `SHORT SHORT SHORT` to `LONG` |
| `SHORTEN` | `(LONG L BITS a) L BITS` | `SHORT SHORT SHORT` to `LONG` |

#### On bytes

| Name | Mode | Sizes |
|---|---|---|
| `=`, `/=`, `<`, `<=`, `>`, `>=`, `EQ`, `NE`, `LT`, `LE`, `GT`, `GE` | `(L BYTES a, b) BOOL` | `SHORT SHORT` to `LONG LONG` |
| `ELEM` | `(INT a, L BYTES b) CHAR` | `SHORT SHORT` to `LONG LONG` |
| `LENG` | `(L BYTES a) LONG L BYTES` | `SHORT SHORT` to `LONG` |
| `SHORTEN` | `(LONG L BYTES a) L BYTES` | `SHORT SHORT` to `LONG` |

#### On characters and strings

| Name | Mode | Sizes |
|---|---|---|
| `ABS` | `(CHAR a) INT` | - |
| `=`, `/=`, `<`, `<=`, `>`, `>=`, `EQ`, `NE`, `LT`, `LE`, `GT`, `GE` | `(CHAR a, b) BOOL` | - |
| `=`, `/=`, `<`, `<=`, `>`, `>=`, `EQ`, `NE`, `LT`, `LE`, `GT`, `GE` | `(STRING a, b) BOOL` | - |
| `+` | `(STRING a, b) STRING` | - |
| `+` | `(STRING a, CHAR b) STRING` | - |
| `+` | `(CHAR a, STRING b) STRING` | - |
| `+` | `(CHAR a, b) STRING` | - |
| `*` | `(STRING a, INT n) STRING` | - |
| `*` | `(INT n, STRING a) STRING` | - |
| `*` | `(CHAR a, INT n) STRING` | - |
| `*` | `(INT n, CHAR a) STRING` | - |
| `+:=`, `PLUSAB` | `(REF STRING a, STRING b) REF STRING` | - |
| `+:=`, `PLUSAB` | `(REF STRING a, CHAR b) REF STRING` | - |
| `*:=`, `TIMESAB` | `(REF STRING a, INT n) REF STRING` | - |
| `+=:`, `PLUSTO` | `(STRING a, REF STRING b) REF STRING` | - |
| `+=:`, `PLUSTO` | `(CHAR a, REF STRING b) REF STRING` | - |
| `=`, `/=`, `<`, `<=`, `>`, `>=`, `EQ`, `NE`, `LT`, `LE`, `GT`, `GE` | `(STRING a, CHAR b) BOOL` | - |
| `=`, `/=`, `<`, `<=`, `>`, `>=`, `EQ`, `NE`, `LT`, `LE`, `GT`, `GE` | `(CHAR a, STRING b) BOOL` | - |

#### On truth values

| Name | Mode | Sizes |
|---|---|---|
| `OR`, `AND`, `&`, `=`, `/=`, `EQ`, `NE` | `(BOOL a, b) BOOL` | - |
| `NOT`, `~` | `(BOOL a) BOOL` | - |
| `ABS` | `(BOOL a) INT` | - |

## The prelude for GNU Algol 68

It is there with `--gnu`.

### Routines that are not allowed

| Name | Mode | Sizes | Why |
|---|---|---|---|
| `errno` | `INT` | - | shared read: the process's error number |
| `argc` | `INT` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `argv` | `(INT i) STRING` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `strerror` | `(INT e) STRING` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `fopen` | `(STRING path, BITS mode) INT` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `fcreate` | `(STRING path, BITS mode) INT` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `fconnect` | `(STRING host, INT port) INT` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `fclose` | `(INT fd) INT` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `fsize` | `(INT fd) LONG LONG INT` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `lseek` | `(INT fd, LONG LONG INT offset, INT whence) LONG LONG INT` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `getchar` | `CHAR` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `putchar` | `(CHAR c) CHAR` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `fgetc` | `(INT fd) CHAR` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `fputc` | `(INT fd, CHAR c) CHAR` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `gets` | `(INT n) REF STRING` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `puts` | `(STRING s) VOID` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `fgets` | `(INT fd, INT n) REF STRING` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `fputs` | `(INT fd, STRING s) INT` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `posix_exit` | `(INT code) VOID` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `perror` | `(STRING s) VOID` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |
| `getenv` | `(STRING name) STRING` | - | transput: POSIX descriptors, streams and the process environment (GNU prelude) |

### Routines that are allowed

| Name | Mode | Sizes | Why |
|---|---|---|---|
| `L_log` | `(L REAL x) L REAL` | none to `LONG LONG` | mathematical function (GNU) |
| `word_log` | `(LONG REAL x) LONG REAL` | - | mathematical function (GNU word form) |
| `word_sin` | `(LONG REAL x) LONG REAL` | - | mathematical function (GNU word form) |
| `word_cos` | `(LONG REAL x) LONG REAL` | - | mathematical function (GNU word form) |
| `word_tan` | `(LONG REAL x) LONG REAL` | - | mathematical function (GNU word form) |
| `word_ln` | `(LONG REAL x) LONG REAL` | - | mathematical function (GNU word form) |
| `word_arcsin` | `(LONG REAL x) LONG REAL` | - | mathematical function (GNU word form) |
| `word_arccos` | `(LONG REAL x) LONG REAL` | - | mathematical function (GNU word form) |
| `word_arctan` | `(LONG REAL x) LONG REAL` | - | mathematical function (GNU word form) |
| `word_sqrt` | `(LONG REAL x) LONG REAL` | - | mathematical function (GNU word form) |
| `word_exp` | `(LONG REAL x) LONG REAL` | - | mathematical function (GNU word form) |
| `string_to_real` | `(STRING s, REF REAL r) BOOL` | - | conversion (GNU: the Report's string to L real; its REF is the caller's name) |
| `string_to_long_real` | `(STRING s, REF LONG REAL r) BOOL` | - | conversion (GNU: the Report's string to L real; its REF is the caller's name) |
| `string_to_long_long_real` | `(STRING s, REF LONG LONG REAL r) BOOL` | - | conversion (GNU: the Report's string to L real; its REF is the caller's name) |

### Operators that are allowed

All of them: arithmetic, comparison or combined assignation (RR 10.2.3).

| Name | Mode | Sizes |
|---|---|---|
| `XOR` | `(BOOL a, b) BOOL` | - |
| `ANDTH` | `(BOOL a, b) BOOL` | - |
| `OREL` | `(BOOL a, b) BOOL` | - |
| `ANDF` | `(BOOL a, b) BOOL` | - |
| `ORF` | `(BOOL a, b) BOOL` | - |
| `THEF` | `(BOOL a, b) BOOL` | - |
| `ELSF` | `(BOOL a, b) BOOL` | - |
| `SET` | `(L BITS a, INT n) L BITS` | `SHORT SHORT SHORT` to `LONG LONG` |
| `CLEAR` | `(L BITS a, INT n) L BITS` | `SHORT SHORT SHORT` to `LONG LONG` |
| `TEST` | `(L BITS a, INT n) BOOL` | `SHORT SHORT SHORT` to `LONG LONG` |
| `FLOOR` | `(L REAL a) L INT` | `SHORT SHORT` to `LONG LONG` |

## Routines for the library alone

The library's pure routines apply these. A program that names one is refused with `E-FFI-13`.

| Name | Mode | What it is |
|---|---|---|
| `pa68_vec_sum_real` | `([] REAL a, INT lo, hi, REF INT ok) REAL` | a vector kernel of the runtime; a REF INT is the caller's private name |
| `pa68_vec_sum_int` | `([] INT a, INT lo, hi, REF INT ok) INT` | a vector kernel of the runtime; a REF INT is the caller's private name |
| `pa68_vec_real_rows` | `(INT op, [] REAL a, b, REF INT done) [] REAL` | a vector kernel of the runtime; a REF INT is the caller's private name |
| `pa68_vec_real_scalar` | `(INT op, [] REAL a, REAL s, REF INT done) [] REAL` | a vector kernel of the runtime; a REF INT is the caller's private name |
| `pa68_vec_real_monadic` | `(INT op, [] REAL a, REF INT done) [] REAL` | a vector kernel of the runtime; a REF INT is the caller's private name |
| `pa68_vec_int_rows` | `(INT op, [] INT a, b, REF INT done) [] INT` | a vector kernel of the runtime; a REF INT is the caller's private name |
| `pa68_vec_int_scalar` | `(INT op, [] INT a, INT s, REF INT done) [] INT` | a vector kernel of the runtime; a REF INT is the caller's private name |
| `pa68_vec_int_monadic` | `(INT op, [] INT a, REF INT done) [] INT` | a vector kernel of the runtime; a REF INT is the caller's private name |
| `pa68_vec_widen` | `([] INT a) [] REAL` | a vector kernel of the runtime; a REF INT is the caller's private name |
| `pa68_vec_real_to_int` | `(INT op, [] REAL a, REF INT done) [] INT` | a vector kernel of the runtime; a REF INT is the caller's private name |
| `pa68_vec_find_char` | `([] CHAR s, CHAR c, REF INT ok) INT` | a vector kernel of the runtime; a REF INT is the caller's private name |
| `pa68_vec_find_last_char` | `([] CHAR s, CHAR c, REF INT ok) INT` | a vector kernel of the runtime; a REF INT is the caller's private name |
| `pa68_vec_count_char` | `([] CHAR s, CHAR c, REF INT ok) INT` | a vector kernel of the runtime; a REF INT is the caller's private name |
| `pa68_vec_ready` | `(INT n) BOOL` | the offer of whole-row work to a device; its effect is time |
| `pa68_vec_offer_real` | `(INT op, [] REAL a, b, REAL s) [] REAL` | the offer of whole-row work to a device; its effect is time |
| `pa68_vec_offer_int` | `(INT op, [] INT a, b, INT s) [] INT` | the offer of whole-row work to a device; its effect is time |
| `pa68_vec_offer_widen` | `([] INT a) [] REAL` | the offer of whole-row work to a device; its effect is time |
| `pa68_vec_offer_entier` | `(INT op, [] REAL a) [] INT` | the offer of whole-row work to a device; its effect is time |

## How the tables are made

`make classification` runs `rt/prelude/gen_classification.py`. It reads the preludes, 1717 declarations, and
writes this document and `src/sema/primitives.a68`, the table that the effects pass reads.

A routine that the script does not know stops it. Whoever adds a routine to a prelude says there to which class it
belongs (Foundation 5.12.1, 6.1, 9.3).

## How this is checked

| Check | What it holds |
|---|---|
| `make check-purity` | document and table are what the script makes; a call of every line, inside an `ASYNC` clause, is taken or refused as said |
| `tests/effects/mod*.a68`, `tests/mod/purity.a68` | the declarations of modules |
| `tests/effects/bounds*.a68`, `tests/run/outerbounds.a68` | the bounds of modes |
