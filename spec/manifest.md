# PA/68 Baseline Manifest

**Manifest version:** 0.1 (draft).

**Status:** companion to the Foundation Specification, Release 1.3.1 with its Amendments 1 to 9 (Foundation §0.2).

This document records every choice that the Revised Report leaves to the implementation and that the Foundation requires
PA/68 to fix. The choices stand in sections 1 to 11.

Every item is part of the compatibility contract. What is not in release 1.0 is said to be so.

### Version increment rule (Foundation §0.4)

A change of one of the following is a compatibility-affecting change and requires a manifest version increment:

- a selected alternative (§6);
- a length or precision (§2);
- the character set (§3);
- an undefined-situation policy (§7);
- the inseparability width or the default memory-model mode (§8);
- the floating-point policy (§9).

The compilation artifact records the manifest version it was produced under (`spec/observability.md` O-4.2).

### Reading conventions

- RR is the Revised Report in the edition of §1; "Foundation" is the Foundation Specification.
- Code is UPPER stropped.
- **shall**, **shall not** and **may** are used as in Foundation §0.8.
- An item with a number of its own (3.1, 5.4, 8.2) is cited by that number.

### Contents

| Section | Subject | Parts |
|---|---|---|
| [1](#1-normative-baseline-text) | the edition of the Report, and its errata | [1.1](#11-the-report), [1.2](#12-later-errata), [1.3](#13-summaries-of-the-report) |
| [2](#2-lengths-and-precisions-foundation-02) | the sizes of `INT`, `BITS`, `BYTES` and `REAL`, their enquiries, wide values, sizes beyond | [2.1](#21-integral-modes), [2.2](#22-bits-and-bytes), [2.3](#23-real-modes), [2.4](#24-environment-enquiries-derived-from-this-section), [2.5](#25-inseparability-of-wide-values-foundation-442), [2.6](#26-sizes-beyond-these) |
| [3](#3-characters) | code points, the encoding of texts, string breaks | [3.1](#31-the-values-of-char), [3.2](#32-standard-characters-rr-1021), [3.3](#33-encodings), [3.4](#34-string-breaks) |
| [4](#4-hardware-representation) | worthy characters, stropping, comments, denotations, operators, Markdown units | [4.1](#41-worthy-characters), [4.2](#42-stropping-regimes), [4.3](#43-typographical-display-features), [4.4](#44-comments-and-pragmats), [4.5](#45-denotations), [4.6](#46-operators-rr-9421), [4.7](#47-gnu-compatibility-mode), [4.8](#48-markdown-documents) |
| [5](#5-profiles-foundation-03-17) | the Report profile and the extended profile | [5.1](#51-the-choice-of-the-profile), [5.2](#52-reserved-words), [5.3](#53-the-record-of-the-profile), [5.4](#54-what-the-report-profile-leaves-as-it-is) |
| [6](#6-selected-alternatives-foundation-04-41) | the orders of elaboration, S1 to S10 | |
| [7](#7-report-undefined-situations-foundation-07-88) | each situation, its detection, the policy, the failure class | |
| [8](#8-memory-model-foundation-44) | the inseparability width, the mode, the environment of a pure routine | [8.1](#81-inseparability-width), [8.2](#82-default-mode), [8.3](#83-relaxed-mode), [8.4](#84-the-environment-of-a-pure-routine-foundation-622-624) |
| [9](#9-floating-point-policy-foundation-5123) | formats, rounding, NaNs, complex numbers | |
| [10](#10-resource-limits-foundation-87) | limits and what happens at them | |
| [11](#11-dependencies) | what PA/68 needs around it | |
| [12](#12-implementation-status) | where the implementation differs from what is specified, or needs a word beside it | |

---

## 1. Normative baseline text

### 1.1 The Report

The base language is the *Revised Report on the Algorithmic Language ALGOL 68* in the edition issued as a Supplement to
ALGOL Bulletin 47.

It incorporates all errata authorised by the ALGOL 68 Support Subcommittee of IFIP WG 2.1 up to the end of 1978.

#### Reference copies

- PDF: https://softwarepreservation.computerhistory.org/ALGOL/report/Algol68_revised_report-AB.pdf
- Chapter files: http://archive.computerhistory.org/resources/text/algol/algol_bulletin/AS47/INDEX.HTM

### 1.2 Later errata

Additional errata adopted after 1978: **none.** Any later erratum adopted shall be listed here individually with its
source and the RR clause it amends.

### 1.3 Summaries of the Report

Where this manifest or the Foundation summarizes Report semantics, the Report remains authoritative (Foundation §0.2).

---

## 2. Lengths and precisions (Foundation §0.2)

### The platform principle

`INT`, `REAL`, `COMPL` and `BITS` are the platform's natural word and floating-point format. On x86-64 Linux, the only
target today, they are

- a 64-bit two's complement word;
- IEEE 754 binary64;
- two binary64;
- a 64-bit word.

#### The other sizes

The shorter and longer modes are fixed around them so that every machine format from 8 to 128 bits has a mode.

A port to another platform keeps the shape of the ladder and restates the widths.

#### Fixed-width names

The Report's `LONG`/`SHORT` scheme is a weak point inherited from the machines of its time. The foreign interface
(companion F §3.3) therefore also offers the same modes under fixed-width names, as platform modes:

- `INT8` … `INT128`;
- `BITS8` … `BITS128`;
- `REAL4`, `REAL8`, `REAL32`, `REAL64`, `REAL80`.

### 2.1 Integral modes

| Mode | Representation | `L max int` |
|---|---|---|
| `SHORT SHORT SHORT INT` | 8-bit two's complement | 127 |
| `SHORT SHORT INT` | 16-bit two's complement | 32767 |
| `SHORT INT` | 32-bit two's complement | 2147483647 |
| `INT` | 64-bit two's complement (the platform word) | 9223372036854775807 |
| `LONG INT` | 128-bit two's complement | 170141183460469231731687303715884105727 |
| `LONG LONG INT` | the same values as `LONG INT` (RR 2.1.3.1.d: lengths beyond `int lengths` repeat the last) | as `LONG INT` |

#### The numbers of sizes

`int lengths` = 2 (`INT`, `LONG INT`); `int shorths` = 4 (`INT`, `SHORT INT`, `SHORT SHORT INT`,
`SHORT SHORT SHORT INT`).

#### `LONG LONG INT`

`LONG LONG INT` is a distinct mode with the values of `LONG INT`. `LENG` between them is the identity on the value.

#### The least value, and overflow

The minimum value of each two's complement mode is −`L max int` − 1; its use is permitted. Arithmetic wraps around (§7).

### 2.2 Bits and bytes

#### `L BITS`

| Mode | `L bits width` | Representation |
|---|---|---|
| `SHORT SHORT SHORT BITS` | 8 | unsigned 8-bit word |
| `SHORT SHORT BITS` | 16 | unsigned 16-bit word |
| `SHORT BITS` | 32 | unsigned 32-bit word |
| `BITS` | 64 | unsigned 64-bit word (the platform word) |
| `LONG BITS` | 128 | unsigned 128-bit word (two 64-bit words) |
| `LONG LONG BITS` | 128 | the same values as `LONG BITS` |

`bits lengths` = 2, `bits shorths` = 4.

#### `BIN` and `ABS`

`L bits width` is the width of the integral mode of the same length. So `BIN` is total on non-negative values, and `ABS`
is total on bits.

`ABS` of a word with its first bit set is the negative integer with that pattern (§7).

`BIN` applied to a negative integral value is Report-undefined. PA/68 yields the two's complement pattern: the low-order
bits of the mathematical value modulo 2^width, not promised to Report programs (§7).

#### `L BYTES`

| Mode | `L bytes width` (characters) |
|---|---|
| `SHORT SHORT BYTES` | 8 |
| `SHORT BYTES` | 16 |
| `BYTES` | 32 |
| `LONG BYTES` | 64 |
| `LONG LONG BYTES` | 128 |

`bytes lengths` = 3, `bytes shorths` = 3.

With `--fold-sizes` (§2.6) further `LONG`s name `LONG LONG BYTES`, further `SHORT`s `SHORT SHORT BYTES`.

#### What a `BYTES` value is

A byte in the sense of RR 10.2.2 is one `CHAR` (§3); a `BYTES` value therefore holds 32 characters of 4 bytes each.

`L BYTES` is the structure of RR 10.2.2.h: one field, a row `[1 : L bytes width] CHAR`, behind a selector no program can
write.

#### What is done with one

- A value widens to that row in a strong position (RR 6.5.1.d) and is straightened to it in transput (RR 10.3.2.3).
- The operations are those of RR 10.2.3.9.

Two situations are `bounds` failures (§7): a string longer than `L bytes width` handed to `L bytes pack`, which RR
10.2.3.9.c leaves undefined, and a place outside 1 to `L bytes width` in `ELEM`.

### 2.3 Real modes

| Mode | Format | `L max real` | `L small real` |
|---|---|---|---|
| `SHORT SHORT SHORT REAL` | FP4 E2M1 (below) | 6 | 0.5 (2^−1) |
| `SHORT SHORT REAL` | FP8 E4M3 (below) | 448 | 0.125 (2^−3) |
| `SHORT REAL` | IEEE 754 binary32 | 3.4028234663852886e38 | 1.1920928955078125e−7 (2^−23) |
| `REAL` | IEEE 754 binary64 (the platform format) | 1.7976931348623157e308 | 2.220446049250313e−16 (2^−52) |
| `LONG REAL` | x87 80-bit extended (FP80): 64-bit significand with an explicit integer bit, 15-bit exponent | 1.18973149535723176502e4932 | 1.0842021724855044340e−19 (2^−63) |
| `LONG LONG REAL` | the same values as `LONG REAL` | as `LONG REAL` | as `LONG REAL` |

#### FP4

FP4 E2M1 is the element format of OCP MXFP4 and of NVIDIA NVFP4:

- 1 sign bit, 2 exponent bits with bias 1, 1 significand bit;
- no infinities or NaN;
- the values ±0, ±0.5, ±1, ±1.5, ±2, ±3, ±4, ±6.

A scalar occupies one byte. Packing two to a byte and the block scales (E8M0 per 32 elements in MXFP4, E4M3 per 16 in
NVFP4) belong to rows and arrive with the GPU extension.

#### FP8

FP8 E4M3 is the OCP Microscaling (MX) element format:

- 1 sign bit, 4 exponent bits with bias 7, 3 significand bits, subnormals;
- no infinities, one NaN pattern (S.1111.111).

#### The numbers of sizes

`real lengths` = 2 (`REAL`, `LONG REAL`); `real shorths` = 4 (`REAL`, `SHORT REAL`, `SHORT SHORT REAL`,
`SHORT SHORT SHORT REAL`).

The real ladder has no 16-bit level. A binary16 or bfloat16 mode, if ever wanted, is an extension-library mode, since
the `SHORT` levels are taken.

`L COMPL` is two `L REAL`.

#### Arithmetic

Arithmetic on the three `SHORT` real modes is performed in binary64 and rounded to the format after every operation
(round to nearest, ties to even).

That gives the correctly rounded result for the format and the same bits in every engine (Foundation §5.12.3).

`LONG REAL` arithmetic uses the x87 extended format directly.

#### A host whose `long double` is wider

The reference interpreter on a host whose `long double` is wider than the x87 format has no `LONG REAL`. The browser's,
built for WebAssembly (`doc/web.md`), has such a host: its `long double` is binary128.

There a program fails with `F-implementation` at the first instruction of its own text that makes, holds or takes a
`LONG` or `LONG LONG` real or complex number. A call of a random generator of those sizes is one.

#### A result beyond the largest value

A result beyond `L max real` in magnitude in a format without infinities (FP8 beyond 448, FP4 beyond 6) is a real
overflow (§7).

The FP8 NaN pattern is the undefined value of that mode. FP4 has none.

#### `L small real`

`L small real` is the smallest `L REAL` x such that 1 + x ≠ 1 (RR 10.2.1). For a binary format with S significand bits
(the implicit bit counted) that is 2^(1−S).

#### Widening (Foundation §9.1)

Widening is total at `SHORT`, at the plain size, at `LONG` and at `LONG LONG`: every integer of the size rounds to a
value of its real format.

The largest `SHORT INT` rounds to 2^31, the largest `INT` to 2^63, the largest `LONG INT` to 2^127.

It is not total at `SHORT SHORT`, where only the integers from −464 to 464 round to a value of FP8 and 109 of the 65,536
are values of it.

Nor is it at `SHORT SHORT SHORT`, where only the integers from −6 to 6 round to a value of FP4 and 11 of the 256 are
values of it.

#### Operators that widen an integral operand

An operator that widens an integral operand (RR 10.2.3.3.o, 10.2.3.5.a to d, 10.2.3.7.p, r, u, w, 10.2.3.11.n, o)
follows Foundation §9.1.

At `SHORT` the integer is rounded to binary32 first, as at the plain size it is rounded to binary64 and at `LONG` to the
x87 format.

At `SHORT SHORT` and `SHORT SHORT SHORT` it enters the binary64 computation at its exact value, and the result is
rounded to the format once.

#### Why the result is exact there

The result is the exact one rounded once for every pair of operands:

- the sums, differences and products of a value of FP8 and a 16-bit integer are exact in binary64;
- no quotient, of such a pair or of two 16-bit integers, is rounded by binary64 onto a rounding boundary of FP8 that it
  does not lie on;
- the same holds for FP4 and the 8-bit integers.

### 2.4 Environment enquiries derived from this section

`L max int`, `L max real`, `L small real`, `L bits width`, `L bytes width` have the values of the tables above for every
length.

`L int width`, `L real width`, `L exp width` are the decimal widths implied by them (RR 10.2.1):

| Size | `int width` | `real width` | `exp width` |
|---|---|---|---|
| `SHORT SHORT SHORT` | 3 | 1 | 1 |
| `SHORT SHORT` | 5 | 1 | 1 |
| `SHORT` | 10 | 7 | 2 |
| plain | 19 | 15 | 3 |
| `LONG`, `LONG LONG` | 39 | 19 | 4 |

### 2.5 Inseparability of wide values (Foundation §4.4.2)

An elementary value is wide when its representation exceeds the inseparability width W = 64 (§8): `LONG INT`,
`LONG LONG INT`, `LONG BITS`, `LONG LONG BITS`, `LONG REAL`, `LONG LONG REAL`.

Assignment to and dereferencing of a name of a wide value are inseparable actions. I1 of Foundation §4.4.2 therefore
holds for every size, and no torn wide value is observable.

#### How the engines store them

- The compiled engines store a wide value in place, in two words.
- The reference interpreter stores a 128-bit integer or word by a single pointer to an immutable record, which is shared
  freely because it is never mutated. A `LONG REAL` it stores in place.

The constituents of a parallel clause are fibers of one thread, which change at the places that `doc/cabi/tasks.md`
lists. None of them lies within the storing or the fetching of a value, so no torn value shows.

In an assignation whose source holds a semaphore operation another constituent goes on at that operation, before the
value is stored.

#### An engine with several threads

An engine that ran constituents on several threads would have to store a wide value by such a pointer or by one 16-byte
aligned 128-bit store. The semantic requirement is only that no torn value is observable.

#### `BYTES`

`BYTES` is not elementary in this sense: it is the Report's structure (§2.2), and the assignment of its row follows the
rule of Foundation §4.4.2 for structured and multiple values.

In the present engines the constituents change as said above, never within the storing or the fetching of a value. So no
partly assigned `BYTES` value is observable in them.

An engine that ran constituents on several threads would have to keep the row behind one pointer, as this section says
of the wide numbers.

### 2.6 Sizes beyond these

The sizes above are all PA/68 provides:

| Modes | Sizes |
|---|---|
| `INT`, `REAL`, `COMPL`, `BITS` | from `SHORT SHORT SHORT` to `LONG LONG` |
| `BYTES` | from `SHORT SHORT` to `LONG LONG` |

The target records them (`longest`, `shortest`, `longest_bytes`, `shortest_bytes` of `src/backend/targets.a68`).

The Report leaves the number of sizes to the implementation (RR 2.1.3.1.d, 10.1.3 Step 5) and has no coercion that
changes a size (RR 6.1.1, 6.5.1.a).

#### More `LONG`s or `SHORT`s

A declarer or a denotation with more `LONG`s or `SHORT`s is refused at compile time (`E-SYN-61`, the parser's), wherever
it stands: a declaration, a cast, a generator, a formal declarer, a union's constituent, a mode declaration, a field, a
row.

#### `--fold-sizes`

With the switch `--fold-sizes` every tool reads such a size as the longest or the shortest, one mode with it, as Algol
68 Genie does.

- `LONG LONG LONG INT` is `LONG LONG INT`, `SHORT SHORT SHORT BYTES` is `SHORT SHORT BYTES`.
- That holds in the program and in every unit it reads.

Identifiers such as `long long long max int` are tags and are not folded.

#### Operators and sizes

The switch makes no operator. `LENG` of a `LONG LONG` value and `SHORTEN` of a `SHORT SHORT SHORT` one stay without a
declaration (their yields in the Report are sizes beyond).

An operator takes operands of one length.

---

## 3. Characters

### 3.1 The values of `CHAR`

`CHAR` is a Unicode scalar value (code points 0 to 1114111 excluding the surrogate range 55296 to 57343), stored as a
32-bit unit (UCS-4). `max abs char` = 1114111.

`ABS` and `REPR` are the code-point mapping. `REPR` of an integer outside the scalar-value range is Report-undefined and
fails with class `undefined value` (§7).

### 3.2 Standard characters (RR 10.2.1)

| Identifier | Value |
|---|---|
| `null character` | `REPR 0` |
| `blank` | `REPR 32` |
| `flip` | `"T"` |
| `flop` | `"F"` |
| `errorchar` | `"*"` |

### 3.3 Encodings

#### Source files

Source files are UTF-8 without byte-order mark. A malformed sequence is a lexical error (`E-LEX-100`) wherever it
stands, in a comment, a pragmat, a string, a format text and the prose of a Markdown source too.

#### The replacement character

The tools read a malformed sequence as the replacement character U+FFFD (the Unicode Standard's substitution of maximal
subparts, at every stage). So the replacement character itself does not stand in a source either.

In a string or a character denotation it is written as the string break `'(uFFFD)`.

#### Text files

Transput of `CHAR` values on external text files is UTF-8, on every channel: there is one conversion key
(`spec/conformance.md` section 4).

### 3.4 String breaks

Inside string and character denotations the apostrophe is the escape character, as the Standard Hardware Representation
requires. Recognised breaks:

| Break | Meaning |
|---|---|
| `''` | apostrophe |
| `'n` | newline (`REPR 10`) |
| `'t` | tab (`REPR 9`) |
| `'r` | carriage return (`REPR 13`) |
| `'f` | form feed (`REPR 12`) |
| `'(` codes `)` | the listed characters |

#### Codes

Each code is `u` followed by four hexadecimal digits or `U` followed by eight. Codes are separated by commas; blanks are
allowed around codes.

A code outside the scalar-value range is a lexical error. So are parentheses without a code, and codes without a comma
between them or with one too many.

#### Quotes, line ends, and what a denotation is

- Two consecutive quote symbols inside a denotation denote one quote symbol.
- A denotation shall not extend over a line end.
- A denotation with exactly one string item is a character denotation (RR 8.1.4.1); any other number of items yields a
  row-of-character denotation (RR 8.3).

---

## 4. Hardware representation

This section records the representation the PA/68 lexer implements. The reference language of RR 9.4 is the model;
deviations are marked.

### 4.1 Worthy characters

The worthy characters are:

- letters `a`–`z`, `A`–`Z`, and digits;
- space, tab, carriage return, newline;
- `" # $ % & ' ( ) * + , - . / : ; < = > @ [ \ ] ^ _ | ! ? ~ { }`;
- the cent sign (U+00A2) as a comment symbol, and U+23E8 (⏨) as an exponent mark.

Any other character outside comments and denotations is a lexical error (`E-LEX-100`).

Base characters are the Unicode code points of these characters.

### 4.2 Stropping regimes

#### UPPER

UPPER stropping is the default. A bold word begins with an upper-case letter and continues with letters of either case,
digits and underscores.

Its identity is its letters and digits folded to upper case: `Node` is `NODE`, `LexResult` and `LEXRESULT` are one
indicant, `Begin` is `BEGIN`.

Tags begin with a lower-case letter.

#### The house convention

| Written so | What |
|---|---|
| in capitals | reserved words, standard indicants and operators |
| capitalised | declared type names |
| in lower case with digits and underscores (`max_value`) | tags |

#### POINT

POINT stropping (`.BEGIN`) is accepted by option: every tool reads the program so with `--point`. The units given and
the modules found are read in UPPER stropping.

In POINT stropping tags may use either case and are folded to lower case.

#### SUPPER

The GNU "SUPPER" regime is accepted as a compatibility regime for ga68 sources only. It is not part of either PA/68
profile.

- Its reserved words are lower-case, including the standard-prelude mode indications `STRING`, `COMPL`, `BITS`, `BYTES`,
  `SEMA`, `FILE`, `CHANNEL`, `FORMAT`.
- Its bold tags have an initial capital.

#### RES

RES stropping is not in release 1.0.

### 4.3 Typographical display features

Spaces, tabs, carriage returns and newlines may appear between any two symbols.

#### Inside a tag

Inside a tag they are insignificant: `rec db query`, `recdbquery` and a tag broken over a line end denote the same tag.
A comment terminates a tag.

Underscores inside a tag are stropping, not content (`foo_bar` is `foobar`). A tag shall not begin with an underscore.

#### Inside a numeral

Inside a numeral, spaces and tabs may separate its symbols (`1 000`, `1 e 5`, `16r ff`); newlines may not.

#### Bold words

Bold words contain no display features. A bold word ends at the first character that is not a letter, digit or
underscore, so `INTi` is the indicant `INTI` and not `INT i`.

Digits after the first bold letter are bold digits. Underscores inside a bold word are ignored.

### 4.4 Comments and pragmats

#### Comments

Comment forms: `# … #`, `¢ … ¢`, `CO … CO`, `COMMENT … COMMENT` and `{ … }`.

A comment ends at the next occurrence of its own opening symbol and does not nest, except that `{ … }` nests and skips
string denotations inside it.

A bold comment symbol closes a comment only when it is a bold word of the regime (`co` in UPPER stropping is a tag).

A comment or a pragmat stands in front of a symbol, never inside a mark of several words (RR 9.1.1.f): not between `GO`
and `TO` (RR 5.4.4.1.b), nor behind `LONG` or `SHORT` (RR 9.4.2.2.c, 8.1.0.1.a). There it is `E-LEX-108`.

#### Pragmats

Pragmat forms: `PR … PR`, `PRAGMAT … PRAGMAT`.

Unknown pragmats are diagnosed, not ignored: by the warning `W-pragmat`, and passed over (`doc/options.md` names the six
that are read).

A pragmat that is passed over has no meaning yet, and may be given one: `PR profile report PR` and `PR memory model
relaxed PR` are named already.

That an accepted program keeps its meaning is not said of a program with such a pragmat.

### 4.5 Denotations

Real denotations have the forms of RR 8.1.2 with exponent marks `e`, `E`, `\` or `⏨`. A point requires a following digit
(`.5` is a denotation, `5.` is not).

Bits denotations use the radices 2, 4, 8 and 16 with the radix digits `0`–`9` and `a`–`f` (lower case, since upper-case
letters are bold).

`LONG` and `SHORT` prefixes are separate symbols.

### 4.6 Operators (RR 9.4.2.1)

#### Their form

| Symbol | Form |
|---|---|
| monad | `% ^ & + - ~ ! ?` |
| nomad | `> < / = *` |
| dyadic operator | a monad or nomad, optionally followed by one nomad, optionally followed by `:=` or `=:` |
| monadic operator | a monad optionally followed by a nomad, optionally followed by `:=` or `=:` (RR 9.4.2.1.K) |

`=` alone is the equals symbol; `:=`, `:=:` and `:/=:` are not operators. The bold alternatives `IS`, `ISNT` and `AT`
(`@`) are recognised.

#### What the standard prelude declares

The standard prelude declares every operator of RR 10.2.3 and 10.2.4 in the representations of its symbols that are
worthy characters or bold words: `&` and `AND`, `~` and `NOT`, `/=` and `NE`, `%*` and `MOD`, `+*` and `I`, ...

`^` is PA/68's own spelling of the up symbol beside `**` and `UP` (or `UP` and `SHL` for bits), wherever the Report
declares that symbol (10.2.3.3.p, 10.2.3.5.g, 10.2.3.7.t, 10.2.3.8.g).

`make check-operators` holds both.

#### What it has beyond the Report's

- `XOR` of bits of every size: a bit is set where exactly one of the operands has it set. Its priority is 3, as that of
  `AND`;
- `ELEMS`, the number of elements of a row, monadic, and with the number of a dimension before it, of priority 8, as
  `LWB` and `UPB` are.

#### Operands of one length

An operator takes operands of one length, as the Report declares it. `LONG INT` times `INT` is no formula, nor
`LONG INT` plus `LONG LONG INT`, although the platform represents the two alike.

### 4.7 gnu-compatibility mode

Only when explicitly enabled, and never under either PA/68 profile, the lexer additionally accepts

- radix-10 bits denotations;
- nestable `NOTE … ETON` comments;
- `'` as a brief `OF`;
- `\` followed by a line end as a continuation inside a string denotation;
- bold words without digits (`4I5` is `4 I 5`), except for the fixed-width names of §2 (`INT32`, `BITS8`, `REAL80`),
  which keep their digits in every mode.

The compiler takes `NIL` as a statement there, and a case clause with a single unit in its in part.

These exist to lex the GNU Algol 68 test corpus and are not representation choices of PA/68.

### 4.8 Markdown documents

A unit whose file name ends in `.a68.md`, or whose first line is three backquotes followed by `markdown`, is a Markdown
document. Text outside fenced code blocks is comment.

#### Fences

A fence is a line of up to three blanks and three backquotes.

| Info string of a block | The block is |
|---|---|
| empty, or beginning with `a68`, `algol68` or `pa68` | program text |
| any other | comment |

Fences inside a format text or a string denotation are not recognised; literate programs keep such texts on one line.

#### Bold words

Inside program text the word between two `**` is a bold word (`**begin**` is `BEGIN`, folded as in 4.2) when

- the opening `**` follows no letter, digit or closing bracket, and
- the closing `**` follows the word at once.

Every other `**` is the operator.

---

## 5. Profiles (Foundation §0.3, §1.7)

### 5.1 The choice of the profile

The command line chooses the profile. A program is read in the Report profile when the tool is given `--report`
(`doc/options.md`), in the extended profile otherwise.

#### Only the program has one

Only the program has a profile. PA/68 texts of the extended profile are

- the units of the standard environment;
- the modules given with `--prelude`;
- the modules found (`spec/modules.md` §6).

#### The pragmat

The pragmat `PR profile report PR` or `PR profile extended PR` is passed over with the warning `W-pragmat`, which names
`--report`.

### 5.2 Reserved words

#### In the extended profile

In the extended profile the following bold words are reserved:

- `DPAR`, `ASYNC`, `AWAIT`, `SNAPSHOT`, `FUT`, `PURE` and `VEC` (Foundation §1.7, `spec/vec.md`);
- those of the module facility, `MODULE`, `DEF`, `FED`, `PUB`, `ACCESS`, `NEST` and `POSTLUDE` (`spec/modules.md` §2).

A declaration of one of the words as a mode indication, an operator or a priority is `E-SYN-53` (`E-MOD-1` for a word of
the module facility), and the message names `--report`.

#### In the Report profile

In the Report profile none of them is reserved: they are ordinary indications.

The module facility is disabled (`spec/modules.md` §1), so a program of the Report profile accesses no module.

### 5.3 The record of the profile

The compiler records the profile in its text: a line `/* pa68 profile: report */` (C) or `# pa68 profile: report`
(assembly) behind the lines of the link pragmats.

A text without it is of the extended profile.

The object and the program name the profile in their record (`spec/observability.md` O-4.2).

#### No reserved word comes from a module

No word of 5.2 is imported from a module (Foundation §1.7, Amendment 6): a module is extended-profile text (Foundation
§0.3) and cannot declare one.

A program of the Report profile that accesses modules (`spec/modules.md` §4.5) does not arise while the facility is
disabled there (5.2).

### 5.4 What the Report profile leaves as it is

#### Comments and Markdown

The comment form `{ … }` and Markdown documents (4.4, 4.8) stay. No Report program contains them outside its comments
and denotations.

Foundation §1.1 gives additional comment forms to the extended profile. Taking them in the Report profile changes the
meaning of no Report program.

#### The standard environment

The identifiers and operators of the standard environment stay, PA/68's additions among them. A program's own
declarations hide them as they hide the Report's.

#### `--gnu` and `--supper`

The regimes `--gnu` and `--supper` (4.2, 4.7) belong to neither profile and combine with `--report`.

---

## 6. Selected alternatives (Foundation §0.4, §4.1)

Each entry resolves a Report-permitted alternative in an observable way. Each is stable: changing it requires a manifest
version increment.

The compiler may deviate from a selected order only where it proves under Foundation §6.5 that the deviation is
unobservable.

| Id | Report alternative | PA/68 selection |
|---|---|---|
| S1 | order of elaboration of the constituents of a non-parallel collateral clause (RR 3.3) | source order |
| S2 | order of the units of row and structure displays (RR 3.3.1) | source order |
| S3 | order of the operands of a formula (RR 5.4.2) | left operand before right operand |
| S4 | order of the primary and the actual parameters of a call (RR 5.4.3) | the primary first, then the parameters in source order (see S4 below) |
| S5 | order of the destination and the source of an assignation (RR 5.2.1.2) | destination first, then source |
| S6 | order of the `FROM`, `BY` and `TO` units of a loop (RR 3.5) | `FROM`, `BY`, `TO`; each elaborated once before the first iteration |
| S7 | order of the bounds in an actual declarer and of the indexers of a slice (RR 4.6, 5.3.2) | source order |
| S8 | order of the operands of an identity relation (RR 5.2.2) | left before right |
| S9 | elaboration of the declarations and units of a collateral declaration (`INT a = 1, b = 2`) | source order |
| S10 | the result of an operator with an integral operand at the two smallest sizes (see S10 below) | the integral operand at its exact value and the exact result rounded once to the format (Foundation §9.1) |
| S11 | which of several specifications that take the value a conformity clause chooses (RR 3.4.2.b, Case C) | the first in the text; those behind `OUSE` after those before it |

#### S4: an identifier as the primary or a parameter

An identifier of a value that is not coerced and whose declaration is surely elaborated is loaded at the call, where its
place cannot be told.

#### S10: integral operands at the two smallest sizes

The situation is the result of these operators at `SHORT SHORT` and `SHORT SHORT SHORT`, where an integral operand
rounds to a value of the format and does not equal it:

- `+`, `-`, `*`, `/` and their assigning forms with a real or a complex and an integral operand;
- `/` with two integral operands.

The clauses are RR 10.2.3.3.o, 10.2.3.5.a, b, 10.2.3.7.p, r, 10.2.3.11.n, o. RR 2.1.3.1.e leaves the deviation of real
arithmetic undefined.

So `SHORT SHORT 0.5 + SHORT SHORT 17` is 18.

The sentence under the heading of section 6 about deviating from a selected order does not apply to S10: it selects a
value, not an order.

#### `PAR` clauses

`PAR` clauses are not covered: their constituents require concurrent progress (Foundation §4.2).

Programs whose outcome depends on concurrent progress of S1 constituents are category 4 (Foundation §4.1).

---

## 7. Report-undefined situations (Foundation §0.7, §8.8)

A program failure terminates all logical tasks, completes pending output on the standard files and emits the diagnostic
(Foundation §8.8).

Programs reaching any of these situations are category 4 or 5 (Foundation §10.4) and obtain no compatibility guarantee.

In the tables "failure" is a program failure. What a row cannot say stands under a heading of its own behind the table.

### Scopes, bounds and places

| Situation | Detection | Policy | Failure class |
|---|---|---|---|
| scope violation not excluded statically | dynamic scope check at ascription, assignation and routine or name publication | failure | `scope` |
| a jump to a label of a clause that is no longer being elaborated | at the jump, before anything is left | failure, on the jumping task's path (see below) | `scope` |
| subscript or trimmer outside the bounds | dynamic check unless proven unnecessary | failure | `bounds` |
| row assignation with mismatching bounds to a non-flexible name | dynamic check, part of the `bounds` check: always in the reference engine, in compiled code unless `--check=no-bounds` | failure | `bounds` |
| a place that a word of bits or bytes does not have, and more than it holds | dynamic check, part of the `bounds` check, on every engine | failure (see below for `--check=no-bounds`) | `bounds` |

#### Places in bits and bytes

| Situation | Failure | With `--check=no-bounds` |
|---|---|---|
| a place outside 1 to `L bits width` in `ELEM` of bits, which RR 10.2.3.8.k has as a subscript of the row of its truth values | at the formula | the formula yields `FALSE` |
| a place outside 1 to `L bytes width` in `ELEM` of bytes (RR 10.2.3.9.b) | yes | the null character |
| a string longer than `L bytes width` in `L bytes pack` (RR 10.2.3.9.c) | yes | the bytes of the first `L bytes width` characters |
| more than `L bits width` truth values in `L bits pack` (RR 10.2.3.8.l) | at the call | the bits of the last `L bits width` truth values |

#### A jump to a clause that is no longer being elaborated

RR 5.4.4.2 terminates the elaboration of the label's series and continues it from the label, which presupposes that it
is being elaborated. The jumps of this row are:

- a jump into a clause of the particular program while the postludes behind a jump to `fin` or a stop that revokes are
  elaborated: the jump to `fin` has left that clause;
- a jump from a constituent of a parallel clause into a clause that another constituent elaborates.

The second would terminate that constituent and continue in its place, giving the jumping constituent no end.

#### What its message names

The message names where the routine the jump stands in was set:

- the setter's call, where the jump is made within a call of a routine a file keeps;
- the routine text otherwise.

Where a file calls a routine it keeps behind the end of the routine's environ, the message of that failure names the
setter's call in the same words.

### Integers and bits

| Situation | Detection | Policy | Failure class |
|---|---|---|---|
| integral overflow (any size) | the `overflow` check | **not undefined in PA/68** (see below) | `integral overflow` |
| `SHORTEN` of an integral value that the shorter size cannot hold (RR 10.2.3.3.r: "if it exists") | none, or the `overflow` check | as an integral overflow (see below) | `integral overflow` |
| `ENTIER` and `ROUND` of a real whose integer the result's size cannot hold, or of an infinity or a NaN | none, or the `overflow` check | as an integral overflow (see below) | `integral overflow` |
| integral division by zero (`%`, `%*`, `MOD`, `OVER`) | check | failure | `division by zero` |
| `ABS` of a `BITS` value whose first bit is set (RR 10.2.3.8.i leaves the integer undefined) | none | the negative integer with the same bit pattern | — |
| `ROUND` of a value halfway between two integers (RR 10.2.3.4.k leaves the choice open) | none | away from zero: `ROUND 2.5` = 3, `ROUND -2.5` = -3 | — |
| a loop whose control would pass the integers: without a `TO` part, or with one that the steps do not meet before the largest or the least integer (RR 3.5.2) | none | the loop ends behind the last value that is an integer; the `overflow` check reports nothing | — |
| `BIN` of a negative integral value (RR 10.2.3.8.l leaves it undefined) | none | yields the two's complement pattern of the width (not promised to Report programs) | — |

#### Integral overflow

The result is the two's complement wrap-around of the mathematical result: a defined result.

The `overflow` check (`--check=overflow`) reports a wrap as a failure for debugging. It is on by default only in the
reference interpreter, the interactive engine and the sessions.

#### `SHORTEN` of integers

The result is the low-order bits of the two's complement value: `SHORTEN` of 2^63 as a `LONG INT` is the least `INT`.

Under the check the failure is "the result does not fit its size" at the formula, on every engine. These are the words
of every narrowing of a result to a shorter size.

An operation whose result overflows the 64-bit word before any narrowing keeps its own message (`**` of a `SHORT` size:
"integral overflow in *").

#### Other forms of `SHORTEN`

- `SHORTEN` of bits is always defined (RR 10.2.3.8.o: the last bits).
- `LONG LONG` to `LONG` is the identity on the value.
- A real beyond the shorter format is a real overflow.

#### `ENTIER` and `ROUND` beyond the integers

RR 10.2.3.4.p says "if one exists". Rule r counts an integer up to the real, which overflows, and yields 0 on a NaN.

The result is the low-order bits of the two's complement of the integer, worked out exactly from the value the real
holds, and 0 for an infinity and a NaN:

- `ENTIER 2.0e19` is 1553255926290448384;
- `ENTIER -9223372036854777856.0` is 9223372036854773760.

Under the check the failure is "the result does not fit its size" at the formula, on every engine. The real check plays
no part.

#### `ENTIER` and `ROUND` within the integers

The result is the exact floor or the integer next to the real, a half away from zero, on every engine and at every size
(`ROUND -0.49999999999999994` is 0).

### Real and complex numbers

| Situation | Detection | Policy | Failure class |
|---|---|---|---|
| real overflow, invalid operation, also in a part of a complex result (§9) | IEEE flags | default `trap`: failure; option `ieee` (§9): infinities and NaNs propagate | `real exception` |
| real or complex division by zero (see below) | IEEE flags | default `trap`: failure; option `ieee` (§9): infinities and NaNs propagate | `division by zero` |
| an integral operand that no real of its size is close to, at the two smallest sizes (see below) | none needed | the operand is taken at its exact value (Foundation §9.1) | `real exception` for a result beyond the format; none for a comparison |
| a comparison with an integer that rounds to the other operand and does not equal it, at the two smallest sizes (see below) | none needed | the exact relation (Foundation §9.1), the documented departure of Foundation §0.4 | none |

#### Real or complex division by zero

One failure class covers every division by zero:

- a real divisor that is zero;
- a complex divisor whose norm is zero, also by underflow;
- a real or complex number to a negative integral power whose power is zero, or has the norm zero, which the Report
  divides 1 by (RR 10.2.3.5.g, 10.2.3.7.t);
- zero to a negative real power (IEEE 754's pow signals division by zero there).

A power is zero, or has the norm zero, where the base is zero, or where the product of the factors is below the smallest
value of the format it is computed in.

#### Operands no real is close to

The situation is an integral operand of an operator that widens it (RR 10.2.3.3.o, 10.2.3.5.a to d, 10.2.3.7.p, r, u, w,
10.2.3.11.n, o) that no real of its size is close to.

That is an integer beyond ±464 at `SHORT SHORT`, beyond ±6 at `SHORT SHORT SHORT`. RR 2.1.3.1.e assumes that every
integer has a real close to it.

- An arithmetic operator yields the exact result rounded once, and a result beyond the format is a real overflow as any
  other.
- A comparison yields the exact relation and is no failure.

Such an integer widened in any other position is a real overflow: the coercion of RR 6.5, a cast among them, and `I` and
`+*` (RR 10.2.3.3.u, 10.2.3.5.e, f).

#### Comparisons that round to equal

The situation is a comparison of a real or a complex number with an integer of its size that rounds to it and does not
equal it, at `SHORT SHORT` and `SHORT SHORT SHORT`.

The Report compares with the integer widened and finds the two equal (RR 10.2.3.5.c, d, 10.2.3.7.u, w). PA/68 yields the
exact relation:

- `SHORT SHORT 448.0 = SHORT SHORT 463` is `FALSE`;
- `SHORT SHORT 448.0 = SHORT SHORT REAL (SHORT SHORT 463)` is `TRUE`.

### Names and values

| Situation | Detection | Policy | Failure class |
|---|---|---|---|
| dereferencing `NIL` | check unless proven unnecessary | failure | `nil dereference` |
| storage read before the program has written it (see below) | none needed | the zero pattern of its mode | |
| use of an undefined value where detected (see below) | where the representation allows detection | failure | `undefined value` |
| whether two names that trims of one row yield are the same (RR 5.3.2.2) | none | never: every trim makes a name of its own (see below) | |
| an application of a declaration before the declaration is elaborated (see below) | a mark of the declaration, which the application tests | failure at the application, on every engine with and without the optimiser, naming what is applied | `undefined value` |

#### Undefined values

The use of an undefined value is one of

- `REPR` out of range;
- an integer raised to a negative power (RR 10.2.3.3.p);
- an invalid `CHAR` in transput;
- the call of a routine nobody assigned, and such a routine given to a C function;
- `AWAIT` of a future that nobody gave a computation, which is completed with an undefined value (Foundation §2.13.6).

#### Storage nobody has written

Storage that nobody has written is no undefined value. It starts as the **zero pattern** of its mode, on every engine,
wherever it is generated, afresh at every elaboration of its generator. `SKIP` yields the same pattern.

| Mode | Its zero pattern |
|---|---|
| integers, reals, complex numbers, bits | zero |
| `BOOL` | `FALSE` |
| `CHAR`, and the characters of `BYTES` | a blank |
| names | `NIL` |
| structures and rows | that of every field and element; a row that is `SKIP` has no elements |

This is the documented pattern that Foundation §5.12.2 asks for storage generated inside deterministic bodies.

Routines, futures and united values have none. The first two are told as above. A conformity clause takes its `OUT` part
for a united value that nobody gave.

#### Names made anew

These yield a name of their own each time:

- a slice with a trimmer, or with fewer subscripts than dimensions;
- the selection of a field from the name of a row;
- the rowing of a name.

So `a[1 : 2] :=: a[1 : 2]` and `a[ : ] :=: a` are `FALSE`.

The name of an element or of a field is one name however often it is made: `a[1] :=: a[1]` is `TRUE`
(`tests/run/left_open.a68`).

#### An application before its declaration

No value is accessed there (RR 4.8.2.b). It is the application of

- an identifier;
- an operator;
- a module declared in a range;
- a mode whose bound is a routine of its own.

An application is also one there

- through the declarer of a mode, elaborated where the mode is applied (RR 4.6.2.c);
- in a routine text that is called where it stands: `INT x = (INT: x + 1)` applies `x` before its declaration.

#### How an early application is found

The compiler warns where a phrase reaches the application through calls (`W-before`).

A declaration that may be applied early has a mark, set where its serial clause begins and behind the declaration, which
the application tests.

A declaration of an input of a session that a jump of the input passes over is tested also where a later input applies
it. No module needs that: its prelude defines no label (Foundation §4.10).

### Parallel elaboration

| Situation | Detection | Policy | Failure class |
|---|---|---|---|
| every live logical task blocked on semaphores and nothing outside that could wake one (see below) | runtime | failure naming the blocked positions | `deadlock` |
| failures in several constituents before their termination, of one parallel clause or of several, or at once on several workers (Foundation §4.3, Amendment 1) | runtime | exactly one is the program failure (see below) | the class of the failure taken |
| zero step in `DPAR FOR` (Foundation §5.6) | runtime | failure of the deterministic body | `loop step` |

#### Deadlock

The situation is that every live logical task is blocked on semaphores with no pending transput, future or external
event. A living durable callback is among the sources of external events (Foundation §4.3, Amendment
3).

It is a program failure that names the blocked positions. Deadlock is assessed only while no failure has occurred
(Amendment 1).

#### Failures in several constituents

The program failure is the first that the runtime detects, and termination is not deferred to choose. The others are
discarded and not reported.

A failure excludes `deadlock`.

### Transput

| Situation | Detection | Policy | Failure class |
|---|---|---|---|
| an event routine of a file that yields TRUE and has mended nothing (see below) | the state of the file, compared where the condition is asked again | failure where nothing of the file has changed, and at a format end where it has no other format | `event not mended` |
| a format that begins again and ends once more while the same value waits for a picture (see below) | the state of the file, compared at the next end | failure where nothing of the file has changed, without another call | `event not mended` |
| a character transput under a format where its line has ended and the line-end routine has not mended it (see below) | at the character | failure | `transput` |

#### An event routine that mends nothing

The situation is an event routine of a file (RR 10.3.1.3) that yields TRUE where the condition it was called for holds
again at the same position. The Report asks it again for ever (RR 10.3.1.6.e to g, 10.3.3.1.a, 10.3.3.2.c).

That is a program failure where nothing of the file has changed; there is no count of calls. A routine that changed
something goes on as the Report says. The policy is a documented departure (Foundation §0.4, §0.7).

A format-end routine that yields TRUE and gives the file no other format is the failure too, whatever else has changed.
The Report leaves that undefined (10.3.5.b), so it is no departure.

#### Where the failure is

The failure is at the program's call of the transput or layout routine during which the event arose, the message naming
the position in the file (Foundation §3.8).

#### The state of the file that is compared

The state is taken before the routine, and compared where the condition is asked again:

- its view by what it holds (event routines, terminator);
- position, logical end, and what was written;
- the format and the place reached in it: the position and the turns left in every format that is open.

No mood is a part of it: a routine that has only turned one has changed nothing (Foundation §3.8, Amendment 8).

A picture taken ahead by a transput of no values does not count as reached. The end of a stream that is read is asked of
its descriptor again first.

For the format end it is asked whether the file has another format.

#### Routines that are not asked again

- The value-error routine is not asked again.
- Nor is the routine for character errors on input. Its suggestion, where it is not expected, is the Report's undefined
  (RR 10.3.3.2.a: `F-transput`).

#### A format that begins again

A format begins again, because the routine for `on format end` yields FALSE or there is none, and ends once more while
the same value waits for a picture.

That is a program failure where nothing of the file has changed, without another call. The Report calls the routine at
every end (RR 10.3.5.b): the second documented departure (Foundation §0.4, §0.7, §3.8, Amendment 7).

#### What ends the comparison there

Where a format begins again, the state of the file, as above, is taken before the routine and compared at the next end,
for each waiting value.

- What was read is no change, nor a variable of the program that a replicator depends on.
- The comparison ends when a value is transput, even one that takes no room, or at a jump.

#### A character behind the end of its line

The transput is that of `put char` and `get char` (RR 10.3.3.1.b, 10.3.3.2.b). `check pos` calls the routine and makes
no newline of its own (RR 10.3.3.2.c, 10.3.1.6.dd).

The messages are "writing beyond the end of the line" and "reading beyond the end of the line". A routine that makes a
newline mends the line, whatever it yields (`doc/transput.md`).

### Resources, contracts and the runtime

| Situation | Detection | Policy | Failure class |
|---|---|---|---|
| exhaustion of the stack, the heap or the tasks (§10; open files that run out are no failure) | runtime, where practicable | controlled failure: of the task whose stack ended, where the runtime can unwind it, else of the program | `resource exhaustion` |
| a false `assert` contract (observability companion O-4.3) | runtime, when the `assert` check is enabled | failure | `assertion` |
| internal inconsistency detected by the runtime | runtime | failure | `implementation` |

### Foreign code

| Situation | Detection | Policy | Failure class |
|---|---|---|---|
| a hole onto C whose required mode does not agree with the type of the C function or object (`spec/foreign_interface.md` §2.1) | none but whether the mode has a C type (`E-FFI-2`) | undefined behaviour outside the language | none |
| C code that keeps the address of storage lent to it beyond the call (`spec/foreign_interface.md` §4.1) | none: it cannot be checked (`E-FFI-3` is never issued) | undefined behaviour outside the language | none |
| a trap in a C function: an invalid access, an arithmetic fault, an abort (`spec/foreign_interface.md` §5.5) | the system's signal | the diagnostic `E-RT-2`, then the signal ends the process | none |

### The scope of a heap name

A name made by a heap generator has the scope of the environ of the particular program's label layer (RR 5.2.3.2.a, Case
B).

That environ is older than every range of the program, the outermost one included: the serial clause of the program
establishes an environ of its own when it declares (RR 3.2.2.b).

A routine text that uses a declaration of the outermost range, and a name of a variable declared there, are therefore
newer than a heap name. Assigning one of them to a heap name is a scope violation:

```algol68 fails F-scope
BEGIN INT base := 40;
      HEAP PROC (INT) INT p := (INT k) INT: base + k;   # failure: scope #
      SKIP
END
```

#### The letter of the Report

The Report leaves the situation undefined. The outermost range lives as long as the program, so an implementation could
take it for as old as the heap.

Others run such programs: Algol 68 Genie does, and two programs of the MC ALGOL 68 Test Set expect it.

PA/68 keeps the letter: the program fails with class `scope`, as for any other range.

#### In a session

What an input of the interactive engine declares stays until the session ends, and is as old as the heap for the inputs
behind it.

So a heap name takes a routine over a declaration of an earlier input there (`doc/repl.md`).

#### What a heap name takes

What follows may be assigned to a heap name:

- a routine text that uses nothing of the program's ranges, which has the primal scope;
- a value;
- a name that is itself made by a heap generator.

### The environ of parameters and operands, and what a call yields

The actual parameters of a call and the operands of a formula are elaborated in an environ of their own, established
around that of the call (RR 5.4.3.2.a, 5.4.2.2).

What the call yields may not be newer in scope than the environ around (RR 5.4.3.2.a, 5.4.2.2).

A bound of a mode declaration is elaborated in an environ around that of the declaration (RR 4.6.2.a).

A name that a local generator makes there is local to that environ: the routine may use it, and it is gone when the call
has ended.

```algol68 fragment
PROC note = (REF INT x) VOID: SKIP;
REF INT keep;
note (keep := LOC INT := 1);                # failure: scope (the assignation) #
REF INT r = (LOC INT := 0) +:= 1;           # failure: scope (the formula yields the name) #
INT v = (LOC INT := 0) +:= 1                # failure: scope, although only the value is wanted #
```

#### The requirement is on the yield itself

So the third line fails like the second: the name would be dereferenced behind the formula.

The same holds for a routine that yields a name of its own locals, or a routine made over them, wherever the caller uses
the yield at once.

Only a yield that is voided is not checked.

#### Other implementations

The Report leaves these situations undefined. Implementations that take such a generator for local to the range around
run the lines above: GNU Algol 68 and Algol 68 Genie do, and three programs of GNU's test suite expect it.

The MC ALGOL 68 Test Set calls the formula a scope error. PA/68 keeps the letter.

### The scope of a routine made inside the body of a future

The body of a future holds what it applies from outside as values of its own, taken when the future is created
(Foundation §5.3.1, §5.3.2b).

A routine text inside the body that applies one of them needs the environ of the body, where the value lies, and so is
newer than the future. It cannot be the future's result (Foundation §2.13.8).

```algol68 fragment
INT base := 10;
FUT PURE PROC (INT) INT f = ASYNC BEGIN PURE PROC add = (INT i) INT: i + base; add END;
PURE PROC (INT) INT g = AWAIT f                         # failure: scope #
```

#### Wherever the value is declared

The rule holds wherever `base` is declared, and for a constant or a routine as for a variable:

- in a range of the program;
- in the outermost range of a module, whose declarations are primal for everything else;
- in an earlier input of a session.

Only the declarations of the standard environment are not held by a body: a routine made inside a body that applies
nothing else is primal and may be its result.

#### A call inside the body

A routine over the body's values may be called inside the body, whose result is then the value worked out.

---

## 8. Memory model (Foundation §4.4)

### 8.1 Inseparability width

The inseparability width W is 64 bits. Together with §2.5 this makes every elementary assignment and dereferencing
inseparable.

### 8.2 Default mode

The default mode is SC-IA (Foundation §4.4.3) for both profiles.

#### How the engines keep it

The constituents of a parallel clause are fibers of one thread (§2.5), so every execution is an interleaving of
inseparable actions, and the accesses are ordinary ones.

An engine that ran constituents on several threads would have to compile accesses to potentially shared locations to
sequentially consistent atomic operations, or to stronger ones (Foundation §4.4.4).

### 8.3 Relaxed mode

Relaxed mode (Foundation §4.4.5, optional) is not provided. `--memory-model=relaxed` is an unknown switch, and
`PR memory model relaxed PR` is passed over with the warning `W-pragmat`.

### 8.4 The environment of a pure routine (Foundation §6.2.2, §6.2.4)

#### Which routines need no record

A pure routine text whose routine is never held as a value needs no record. The routine exists for the length of its
calls, where what it applies is as it was at its elaboration.

A routine is never held as a value when it is declared, only ever called, captured by no deterministic body and applied
by no pure text that is itself held.

#### What is copied

The elaboration of any other pure routine text copies into a record of the heap every value the text applies from
outside that could end or change while the routine value exists:

- what is declared in a routine, a body, a loop, a choice or any range that can be elaborated more than once;
- what a deterministic body around the text holds.

Rows and structures are copied as values are (their storage is immutable and shared).

#### What is not copied

What is declared in a range that is elaborated exactly once is not copied. Such a range is

- the outermost range of a module or of the particular program;
- a closed clause standing directly in such a range with no label before it.

Such a declaration is never ascribed again, its readiness is established statically (`E-PURE-2`), and the routine reads
it where it is.

#### The records

The pure routine texts of one defining list that apply one another share the layout of one record. Each member's value
has a record of its own with the same contents.

A record also keeps the ages of the environs that routines made inside the text need for their own scopes.

It is unreachable for the program and is released by the collector.

#### The scope of such a routine value

The scope of the routine value is that of its necessary environ, as for any routine text.

Its record gives no permission that scope does not give, and a future that holds the routine has that scope.

#### Jumps

A jump in a position that requires a pure routine is rejected (`E-CAP-3`): the routine it would make leaves itself.

---

## 9. Floating-point policy (Foundation §5.12.3)

| Item | Choice |
|---|---|
| formats | §2.3: FP4 E2M1, FP8 E4M3, binary32, binary64, x87 extended |
| rounding | round to nearest, ties to even; no runtime rounding-mode changes |
| rewrites | none that change values: no fused multiply-add contraction, no reassociation, no excess precision, subnormals preserved |
| `sqrt` | correctly rounded for every format |
| other RR 10.2.3.12 functions | one documented implementation per function and format, identical bits in every execution mode: PA/68's own text in the runtime core (`rt/core`, `doc/floating.md`) |
| conversions | correctly rounded: widening, `ENTIER`, `ROUND`, denotations, `whole`, `fixed`, `float` |
| operators with an integral operand | Foundation §9.1 (see below) |
| exceptions | default `trap` (failure class `real exception`); `PR real exceptions ieee PR` selects `ieee` for the program, as `--check=no-real` does |
| NaNs | under `ieee` their sign and payload are the same on every engine (see below) |
| reductions in extension libraries | fixed association trees depending only on bounds (Foundation §5.12.3 item 7) |

### Operators with an integral operand

At `SHORT`, the plain size, `LONG` and `LONG LONG` the integer is widened to the real format of its size first, as the
Report writes it, and enters the operation with no more precision.

At `SHORT SHORT` and `SHORT SHORT SHORT` it is taken at its exact value (Foundation §9.1; §2.3; S10 of §6; the two rows
of §7).

### NaNs

Under `ieee` (the check `real` off) a NaN's sign and payload, which a program sees through foreign code, are the same on
every engine.

§12 says what the reference engine cannot hold.

#### Operations of binary64 and binary32

The rule is that of `+`, `-`, `*`, `/`, their assigning forms and their forms with an integral operand, and `**`,
but for `1 ** x` and `x ** 0` ([Powers that are 1](#powers-that-are-1)).

| Operands | Result |
|---|---|
| a NaN among them | the left NaN operand quieted (sign and payload kept, the quiet bit set), else the right one |
| no NaN, and the operation is invalid | the processor's default NaN: the sign set, quiet, no payload (`fff8000000000000`, `ffc00000`) |

An invalid operation is `0 / 0`, an infinity less an infinity, `0 * ` an infinity, `sqrt` and `ln` of a negative number.

`SHORT REAL ** INT` is computed in binary64 and rounded once, on every engine.

#### Operations of the x87 format

The operations of `LONG REAL` and `LONG LONG REAL` have the processor's rule. They are `+`, `-`, `*`, `/`, their
assigning forms and their forms with an integral operand, and `**` with an integral exponent, a product by product.

`x ** 0` is the exception: no product is formed ([Powers that are 1](#powers-that-are-1)).

| Operands | Result |
|---|---|
| two NaNs | the one with the larger significand; of equal significands the positive one; a quiet one before a signalling one |
| one NaN | that NaN quieted |
| no NaN, and the operation is invalid | the default NaN `ffff c000000000000000` |

#### Signs and changes of size

- Monadic `-`, `ABS` and `+` change the sign bit alone (a signalling NaN stays one).
- `LENG` and `SHORTEN` keep the sign and the payload's leading bits, quieted.
- A conversion between two sizes of one format (`LONG REAL` and `LONG LONG REAL`, both the x87 format) changes nothing
  of the value, a signalling NaN included.

#### Functions

A function of RR 10.2.3.12, `**` of two reals and `ARG` of a NaN yield that NaN quieted. Of two NaN arguments they take
the left one, the real part before the imaginary one, at every size.

The x87 rule is the rule of the operations alone. Two powers are the exception to both: the next heading has them.

#### Powers that are 1

`1 ** x` and `x ** 0` yield 1 even where x is a NaN. IEEE 754's `pow` does so for a quiet NaN; here it holds for a
signalling one too.

So does `x ** 0` with an integral 0, at every size: the Report begins with 1 and multiplies no times (RR 10.2.3.5.g).

A complex number to the power 0 is `1 I 0` by the same rule (RR 10.2.3.7.t). `tests/run/nan_powers.a68` holds all of it.

#### The two smallest formats

FP8 holds one NaN of each sign. FP4, which has none, holds a NaN result as FP8 does.

### Complex results

The parts of a complex result follow one formula on every engine, every step a real operation by the rules above.

#### The formula

| Result | Formula |
|---|---|
| `a * b` | (re a × re b − im a × im b, re a × im b + im a × re b) |
| `a / b` | (re a × re b + im a × im b, im a × re b − re a × im b), each divided by re b × re b + im b × im b |
| `ABS a` | the square root of re a × re a + im a × im a |
| `a ** n` | \|n\| products from 1, divided by the norm for a negative n |

RR 10.2.3.7.m's formula for `/` has the same values for numbers, and other NaNs.

#### The format it is computed in

| Size | Computed in | A part is rounded once to |
|---|---|---|
| `COMPL` | binary64 | |
| `SHORT COMPL` | binary64 | binary32 |
| `SHORT SHORT COMPL` | binary64 | FP8 |
| `SHORT SHORT SHORT COMPL` | binary64 | FP4 |
| `LONG COMPL`, `LONG LONG COMPL` | the x87 format | |

`I` and `+*` of two integers widen each to the real of the size.

#### Without the real check

Under `ieee` a part is whatever the formula gives, a division by a zero norm included: `(1 I 0) / (0 I 0)` is two
default NaNs.

#### Under the real check

Under `trap` a divisor's or a negative power's zero norm is a division by zero.

A complex result with a part that is not finite fails as a real result does, the real part first:

| Part | Failure |
|---|---|
| a NaN | "invalid real operation" |
| an infinity | "real overflow" |
| a part of a `SHORT COMPL`, `SHORT SHORT COMPL` or `SHORT SHORT SHORT COMPL` beyond its format after its rounding | "real overflow in a short real" |

The complex results are those of `+`, `-`, `*`, `/`, `**`, their assigning forms, the monadic `-`, `+` and `CONJ`.
`ABS`, `ARG`, `RE` and `IM` are real results.

#### What the check leaves alone

An assigning form whose result fails leaves the name as it was.

The formula's steps are not checked one by one, so `(1 I 0) / (1e200 I 1e200)` is (0, -0). That is the rule of §7, the
way `REAL ** INT` is checked.

### Work on devices

Work on devices follows this section (companion V §7). That includes the bits of a NaN under `ieee`: a device's NaNs are
given the host's bits (companion V §4.1).

---

## 10. Resource limits (Foundation §8.7)

The limits of this section are the limits as they are.

### Memory, stacks and tasks

Exhaustion is here a failure of the class `resource exhaustion`, but for the worker threads, whose number is an option
and no failure.

| Resource | Limit |
|---|---|
| stack of the user task | the operating system's (8 MiB default on Linux), or the size the program asks for (see below) |
| stack of a `PAR` constituent, and of a worker that runs deterministic children and futures | 256 MiB, or the size the program asks for (see below) |
| depth of the calls in the reference interpreter | 100 000, or `PA68_CALL_DEPTH` (see below) |
| heap | available virtual memory |
| simultaneously existing logical tasks | none of its own: the memory |
| worker threads | 1, or as many as `PA68_WORKERS` says: 0 for the number of processors, no more than 4096 |

#### The stack of the user task

The size the program asks for is that of `PR main stack SIZE PR` or `PA68_MAIN_STACK`. It is a stack of its own, the
guard of 1 MiB below it not counted.

#### The stacks of constituents and workers

The 256 MiB are taken as they are used, with a guard of 1 MiB below them. The size the program asks for is that of
`PR task stack SIZE PR` or `PA68_TASK_STACK`.

#### The depth of calls in the reference interpreter

The interpreter's activations lie on the heap. Its depth is counted along the chain of calls and creations: a task
starts at its creator's depth.

The limit is raised, never lowered, to a call per 48 bytes of the main stack in force. That is `PA68_MAIN_STACK` where
it is set, else the largest the program's units ask for.

A recursion with large activations takes more memory before it reaches the limit.

### Files

| Resource | Limit | Exhaustion behaviour |
|---|---|---|
| open files and channels | operating-system limit | no failure: the routine that opens yields the system's error number |

### Rows and sources

| Resource | Limit | Exhaustion behaviour |
|---|---|---|
| row dimensions | none of its own | |
| the elements of a dimension of a row | `max int`; the bounds are any integers, and a dimension whose upper bound is less than its lower one has none | failure, class `implementation` |
| a bound that a trim yields | an integer: `d + (u - l)`, worked out exactly | failure, class `implementation` |
| the elements of one row | less than 2^47 bytes (the user address space of x86-64 Linux) | failure, class `resource exhaustion` |
| a value that a native engine lays out, or that a C function is given or yields: [which](#values-of-two-gibibytes) | less than 2^31 - 16 bytes | static error (`E-MODE-148`) |
| nesting depth of the source (brackets, clauses) | 1024 | static error (`E-SYN-1`) |

### Depths the coercer reaches

| Resource | Limit | Exhaustion behaviour |
|---|---|---|
| the steps of one coercion: dereferencings, calls, rowings, widenings (see below) | 40 | static error (`E-MODE-110`) |
| clauses inside one another whose yields are balanced, in a position that is not strong (see below) | 40 | static error (`E-MODE-127` for an operand, else `E-MODE-113`) |

The message is that of a coercion or an operator that does not exist. It does not name the limit.

#### The steps of a coercion

A `REF REF ... INT` with 40 `REF`s becomes an integer in one coercion; with 41 it is refused.

A uniting, a voiding or a straightening ends a coercion and is not counted.

A value that is called, sliced, selected from or asked for its bounds may stand behind any number of names, and so may a
routine that is called as a statement.

An alternative of a choice clause may not. The clause has one mode, and what each alternative does to reach it is a
coercion of at most 40 steps.

#### Balanced clauses inside one another

A choice clause counts one. A part of it that is a serial clause counts one more, and so does `BEGIN ... END` around it.

As an operand `(b | 1 | ...)` therefore stands at most 20 deep in itself.

An operand always comes under the limit. In a meek, weak or soft position some texts do and others are taken at any
depth.

In a strong position (the source of an identity declaration, an actual parameter) there is no such limit.

### Warnings

| Resource | Limit | Exhaustion behaviour |
|---|---|---|
| the warnings of the parser about one unit | 100 | the rest is not told |
| the warnings of each later pass | 200 | the rest is not told |

An error is told however many warnings stand before it.

### Device memory

Device memory: not a program resource; its exhaustion is handled by the implementation (§4.4 of companion V), whose
collector reclaims vector storage as it reclaims the heap, with an allowance per device's memory; a device lost while it
holds the only copy of values the program still holds: failure, class `resource exhaustion`, "the device that held these
values was lost".

### An exhausted stack or memory

#### On the compiled engines

A program compiled natively or through C, and one run by the interactive engine, ends with the failure
`resource exhaustion` and status 71 at

- an exhausted stack;
- memory the system refuses, to the program or to the runtime's own tables.

For the stack the position is not reported. What the program had written to its standard output is written first.

#### In the reference interpreter

The reference interpreter ends a recursion deeper than its depth of calls with the same failure and line, at both
stages.

The line is chosen as the native engine at one worker chooses it: a task made inside a constituent of a `PAR`, at any
depth, has the constituent's line.

Memory the system refuses to the interpreter built by the bootstrap compiler ends it with the abort of that compiler's
runtime.

### How the end of a stack is found

The end of a stack is a fault in the guard of the stack in use:

- the main thread's: the end its limit gives it, or the gap of the system above a mapping that lies closer;
- a worker's or a constituent's.

A fault anywhere else is the system's, also one just above a stack. Where the main thread's stack has no limit, a fault
near the stack pointer is taken for the end of the stack.

The native code touches a frame, a task's frame or stack arguments of more than 64 KiB page by page from the top down.
So no frame steps over a guard of 1 MiB.

### The end of a stack in a task

In a task the end of a stack is that task's failure (Foundation §5.11.1) where the runtime can unwind the task safely.

As any failure it is selected (Foundation §5.11.2), propagated by `AWAIT`, and dropped where nobody observes the task
(Foundation §5.10).

In a session an input whose stack ends fails, and the session goes on.

The end of the stack of a program's user task or of a constituent of a `PAR` stays a program failure (Foundation §8.8).

Where the runtime can unwind a task differs by engine (Foundation §8.7, "where practicable"). The reference interpreter
can always, at both stages. Its end is its depth of calls (100 000 by default, `PA68_CALL_DEPTH`), the same in every
task.

#### Where the compiled engines can unwind

The compiled engines are the native one, the one through C, the interactive engine and the compiled session.

| Where the end of a task's stack comes | Outcome |
|---|---|
| in the program's compiled code, the pool's lock not held, no group begun and not joined | the task's failure |
| at a poll, an `AWAIT`, the begin of a group or a parallel loop entered with less than 16 KiB left (the runtime keeps that much for what it does below such an entry) | the task's failure |
| inside the runtime or a foreign function, beyond those 16 KiB | the program ends |
| with the pool's lock held, or with a group begun and not joined | the program ends |
| on a helper thread | the program ends |

Natively every routine that is not bare reads its stack 16 KiB below its frame at its entry, so a helper of the runtime
it calls meets no end first. Through C there is no such probe.

#### What that means for a recursion

Take a recursion in a task whose levels make a row, join a string, call `sin` through C or begin a `DPAR`.

- Natively and on the interactive engine its end is the task's failure. A future nobody awaits is dropped with it, and
  the program goes on.
- Through C the end can come inside the runtime or the foreign function. It then ends the program with
  `F-resource-exhaustion`.

### The stacks a program asks for

A program says the stacks it needs with `PR main stack SIZE PR` (the user task) and `PR task stack SIZE PR` (a worker's
and a constituent's).

SIZE is digits with K, M, G or T, from 64K to 1T (`doc/options.md`).

Every unit may say so as much as the program: a module given, found, of the library or compiled apart (in its
interface).

Each stack is the largest any unit asks for. Where the program asks for less than a module, the larger is taken with
`W-stack`.

#### What is in force when the program starts

`PA68_MAIN_STACK` and `PA68_TASK_STACK` override the result when the program starts, exactly. A value that is no size
ends the program with status 2.

Where a main stack is asked for, the user task runs on a stack of its own in the main thread, whatever the shell's
limit. A worker's and a constituent's stacks have the size asked for.

#### The reference interpreter's depth

The reference interpreter raises its depth of calls to a call per 48 bytes of the main stack in force, where that is
larger than its depth.

The variable's stack is in force where it is set, as on the compiled engines.

The 48 bytes are the least a compiled engine takes for a level: the smallest recursion through C.

Nothing lowers the depth during the run. A constituent of a `PAR` there still counts its calls along the chain.

#### In a session

A session's stacks are fixed when it starts, by the standard environment, the modules given with `--prelude` and what is
found for them, and the variables. A stack pragmat of an input is passed over with `W-stack`.

A session of the interactive engine that PA/68 compiled (`pa68i` of stage 1), with more than one worker, may have made
workers for its own compilation before a program it runs asks for its task stack.

Those workers keep the stack they were made with.

### What differs between the engines

The outcome of a program whose task exhausts its stack can differ between the reference interpreter and the compiled
engines.

It can differ between the compiled engines where the end comes inside the runtime on one and in compiled code on the
other.

#### The line of the failure

Where both make it the task's failure, the line is the same. On every engine the task path is written whole up to 2000
characters, and longer as its first 2000 characters and `...`.

So a recursion through `DPAR` clauses names the same path wherever its stack ended (`tests/stackend/nested_end.a68`).

#### The count of a note

The count of a note does not agree. An `AWAIT` that an outcome passes again in a row is one note with its count,
`(N times)`, and through futures the count is the depth at which the stack ended.

The notes are counted for every outcome, also in a program that exhausts no stack. A failure at the bottom of a
recursion through 40 futures has one line, `... propagated through AWAIT (39 times)`.

#### How long it takes

On the compiled engines, with several workers, a failure can take long to come up a deep recursion through `DPAR`
clauses or awaited futures, as the end of its stack does. The pool walks the chain at every level.

### Which unit of a `DPAR` fails

The failure of a `DPAR` or a `DPAR FOR` is selected by Foundation §5.11.2 as always: the lowest-numbered unit that
fails, once the units before it have terminated.

Whether a unit's stack ends, and so whether it fails at all, depends on the stack that runs it:

- its creator's, what is left of it (the user task's is the system's limit, 8 GiB under the tools);
- a worker's (256 MiB).

#### An example

In `DPAR (depth (1500000), a[9])` the first unit fails or not by the stack it ran on. With one worker that is the user
task's:

| The user task's stack | Selected with one worker |
|---|---|
| 8 MiB, what Linux gives a main thread by default: a program compiled natively or through C | the first unit's `F-resource-exhaustion` |
| 8 GiB, what the interactive engine gives itself | the second unit's `F-bounds` |

With several workers the unit runs on the user task's stack in one run and on a worker's in another. So the outcome can
change from run to run.

#### Outside the determinism promise

Resource exhaustion is outside the determinism promise (Foundation §8.7, §5.13).

The sizes are the program's to set (see "The stacks a program asks for").

With both stacks of one size every compiled engine gives such a unit the same stack whatever ran it, but for what its
creator has used of its own where it runs the unit in place.

A program that asks for enough meets no end, and its outcome is the Report's on every engine.

### Values of two gibibytes

#### What a native engine refuses

The native engines are a program compiled natively, an object for linking, the interactive engine and its session. The
size of a value and the offsets of its fields are signed numbers of 32 bits in their text.

A mode whose value takes 2^31 - 16 bytes or more is refused (`E-MODE-148`). The message names the mode and the limit and
stands at the first unit that needs the size.

That is a unit whose value has the mode, is a name of it, or is a row of such elements or a name of one.

#### What is taken

A mode that is only declared is taken. So is one in a routine that a program does not need, because such a routine has
no text. The interactive engine compiles every routine.

A row's elements are not counted: a row is a descriptor, whatever its elements take together.

#### Values that stand together

The same limit holds for the values that one routine holds at once. It holds for what one unit hands on, with a page
beside it: the arguments of a call, the values a task takes with it.

The interactive engine gives each value of a program's outermost range a place of its own. So it can refuse a program
there that is compiled natively.

#### Through C and in the reference interpreter

Through C the C compiler lays values out, and larger ones are made and used. The reference interpreter keeps the parts
of a value one by one and has no such limit.

So the engines differ in the values they can hold. A program that two of them take has the same values on both.

#### C functions and C objects

What a C function is given and yields, by value or behind a name, and a C object have the limit on every engine. So has
what one function is given and yields together.

So has a row that the reference interpreter lends to a C function: one of that many bytes is the failure
`implementation`.

### Rows whose bounds lie far apart

The bounds of a row are any integers, as the Report has them (RR 2.1.3.4.b, c).

#### A dimension without elements

A dimension whose upper bound is less than its lower one has no elements, however far apart the two lie. The row is made
and used as any row without elements (`[max int : - max int]`).

The difference of such bounds is no integer. No engine, no text of the prelude and none of the library forms a number of
elements from it without comparing first.

#### A dimension with elements

A dimension that has elements has an integral number of them.

A generator with a dimension from `l` to `u`, `u - l` above `max int - 1`, is the failure `implementation`, whatever its
other dimensions are: "a bound, or the number of elements of a dimension, beyond the integers".

#### The bounds of a trim

The bounds of a trim are `d` and `d + (u - l)` (RR 5.3.2.2.a), worked out exactly.

A trim whose upper bound is no integer is the failure `implementation` too. It is made wherever that bound is an
integer, also where the difference `u - l` of a trim without elements is none.

#### A program's own arithmetic

A program's own arithmetic on bounds is integral arithmetic. `UPB a - LWB a + 1` of such a row wraps, and
`--check=overflow` reports it; `ELEMS a` is the number of elements.

#### A row beyond the address space

A row whose elements would take 2^47 bytes or more is the failure `resource exhaustion`
(`a row beyond the address space`).

The same holds for the row a `DPAR FOR` would yield, for a text `n` times and for a number laid out in a width of so
many characters.

#### Where they are refused

Each such row, trim, text or number is refused where it is made, before any storage is taken, with its position, on
every engine. The dimensions are asked first.

A row below that limit which the data stack or the system's memory does not hold is the exhaustion of "An exhausted
stack or memory".

#### The first-stage reference interpreter

The reference interpreter built by the bootstrap compiler keeps bounds and numbers of elements in the 32 bits of its
host. For what those do not hold it fails with `implementation`.

---

## 11. Dependencies

| Dependency | Role | Status |
|---|---|---|
| Linux on x86-64 | first and only supported target: x86-64-v4 (AVX-512 F, BW, CD, DQ, VL) by default and in every release package, x86-64-v3 or the x86-64 baseline in a build bootstrapped for it (`PA68_MARCH`) | fixed |
| C compiler (GCC) and the C runtime library | the bootstrap stage, programs compiled through C, assembling and linking native programs; `libc` for system calls through the foreign interface | permanent |
| Rust toolchain, stable, `extern "C"` only | hardware-level runtime layer (threads, synchronization, stacks, memory, signals) and the collector core | permanent |
| GNU Algol 68 (GCC ≥ 17) | compiles stage 0 only | bootstrap only |
| Algol 68 Genie | test oracle for transput, formats and `PAR` | development only, never a runtime dependency |
| external devices | standard input, output and error as text channels; files by path; no other devices | fixed |
| the drivers' libraries of attached devices: `libcuda.so.1`, `libOpenCL.so.1` and the vendors' installable client drivers (companion V, `spec/vec.md` §8) | loaded at run time where a list of devices names them (`--vec`, `PA68_VEC`), never linked | only where devices are named |

A compiled program depends at run time only on

- `libc` (with `libm`) and GCC's `libgcc_s`;
- the PA/68 runtime, which is linked into it;
- the libraries that its link pragmats name (`spec/foreign_interface.md` §7.1).

---

## 12. Implementation status

### What is there

- Every diagnostic code of Foundation §10.3.1 has its positive and negative test, but for two that need none there:
  `E-LEX-1`, which Amendment 6 retired, and `E-PURE-4`, which no program is known to reach (`doc/diagnostics.md`).
- The purity classification is `doc/purity.md`.
- The floating-point policy is implemented, and `make check-fp` shows the reference, C and native engines agreeing bit
  for bit.
- The first extension libraries are `rt/lib` (`doc/libraries.md`).

### How to read the tables

Every engine implements this manifest with the deviations documented here: the reference interpreter, the C path, the
native path and the interactive engine (`doc/validation.md`).

The *stage-0* engines are built by the bootstrap compiler, the *stage-1* engines by PA/68 itself (`doc/bootstrap.md`).

In the tables "as specified" is said of the column before. "Below" leads to a heading behind the table.

The conformance statement (`spec/conformance.md`) says, construct by construct, what of the Foundation, the Report and
the companions is implemented.

#### Everything else

Everything else in §§1, 3.4, 4, 5, 6 and 7 is implemented as written and exercised by the corpora (`make check`), but
for the limits of single engines that `spec/conformance.md` lists in its section 11.

### Sizes

| Item | Specified | Implemented |
|---|---|---|
| §2.1 integral sizes | 8, 16, 32, 64, 128, 128 | as specified (`tests/run/sizes.a68`, `wide.a68`): the reference engine keeps the 128-bit values in a software word of 16-bit limbs (`src/engine/widenum.a68`), the C backend in `__int128` |
| §2.2 bits, bytes | 8, 16, 32, 64, 128, 128; bytes of 8 to 128 characters | as specified; `L BYTES` is the Report's structure in every engine (`tests/run/bytes.a68`, `tests/transput/bytes.a68`, `tests/modes/bytes.a68`) |
| §2.3 reals | FP4, FP8, binary32, binary64, FP80, FP80 | as specified in compiled code (`long double`); the reference engine: below |
| §2.4 enquiries | derived | as specified; the stage-0 reference engine reports its host's `long max real` and `long small real` |
| §10 limits | as in §10 | the data stack of a program is 1 GiB (`doc/cabi/storage.md`) |

#### `LONG` reals in the reference engine

- The stage-0 reference engine, compiled by ga68, computes the `LONG` reals in its host's binary64 and is not the
  reference for them (the stage-1 engine is).
- Every size's conversions to text run in that size (`tests/run/longreal.a68`).
- The reference engine built for WebAssembly, the browser's, refuses them at the program's first `LONG` real (§2.3,
  `tests/web/fail_long_real.a68`).

### Characters and representation

| Item | Specified | Implemented |
|---|---|---|
| §4 representation | the house convention, comments in braces, Markdown units | implemented: mixed-case bold words, `{ }`, Markdown units (`tests/lex/conventions.a68`, `literate.a68.md`) |
| §3.1 `REPR` out of range | failure `undefined value` | checked on every engine: a negative integer, a surrogate code, an integer above `max abs char` (`tests/run/fail_repr*.a68`, `repr_range.a68`) |
| §3.3 encodings | UTF-8 | as specified; standard input is line-buffered |

Binary transput stores the Report's book characters in each value's own size (`doc/transput.md`), a `BYTES` value as the
characters of its row.

### Clauses and declarations

| Item | Specified | Implemented |
|---|---|---|
| RR 3.2.1.b a semicolon before the closing symbol of a clause | not produced by the syntax | accepted with a warning (below) |
| RR 4.4.1.b, d, f, 4.5.1.b, c the source of a declaration without a declarer (`PROC f = ...`, `PROC f := ...`, `OP x = ...` without a plan) | a routine text | a routine text; for an identity declaration any unit of a routine mode as well (below) |
| RR 4.6.2.c a bound that applies its own mode again | elaborated where the mode is applied; the recursion is the run's | a routine of its own (below) |
| RR 4.7.1, 4.6.1.b deflexing | a value has no flexible row inside it, at any depth; a formal declarer specifies a deflexed mode | as specified, for values and in the mode table itself (below) |
| Foundation §2.13.5.1 reference-distinguished operator families | rejected with `E-PURE-4` | no check of its own and no such diagnostic (below) |

#### A semicolon before the closing symbol

A semicolon before the closing symbol of a clause is accepted, told as `W-separator` and taken as if it were not there,
also behind the last unit of a program written without `BEGIN` and `END`.

Algol 68 Genie and GNU Algol 68 take it silently, and valid programs of both their test suites have it
(`tests/run/separator.a68`).

These are errors:

- a comma, a label or `EXIT` with no unit behind it;
- a unit behind `EXIT` with no label;
- a declaration in front of `EXIT`;
- an empty clause.

#### A second name of a routine

An identity declaration without a declarer takes any unit of a routine mode as its source: `PROC h = fs[1]`,
`PROC q = (c | f | g)`.

Such a declaration makes a second name of a routine, of the mode of its source.

The second name is an extension of PA/68's in both profiles, which its own texts use.

#### Other sources

- A source of no routine mode is `E-MODE-147`.
- A source of a procedure variable or an operation that is a routine but no routine text is `E-MODE-147` too.
- `PURE PROC` before a source that is no routine text qualifies nothing, so that source has a `PURE PROC` mode or it is
  `E-MODE-3`.
- `PURE OP` takes a routine text alone (Foundation §6.3), with a plan (`E-MODE-152`) as without one (`E-MODE-147`): a
  hole marked `PURE` is called in such a text.

The tests are `tests/run/proc_source.a68`, `tests/run/fail_proc_source.a68` and `tests/run/fail_pure_op_source.a68`.

#### A bound that applies its own mode again

A mode whose bound applies the mode again through its generators is a routine of its own whatever branch is taken:
whether a branch is taken is not decidable. Its price is that such a mode is

- refused inside an `ASYNC` clause or a pure text that applies it from outside (`E-EFF-100`);
- refused in a module compiled for linking (`E-MOD-21`);
- a failure where it is applied before its declaration is elaborated, also where the branch is never taken
  (`tests/run/fail_bound_untaken_*.a68`).

Making routine bounds at the beginning of their range would lift the last.

#### Where modes are deflexed

A formal declarer specifies the deflexed mode wherever it stands: in a routine mode, `PURE` or not, after `FUT`, in a
union, and by itself (Foundation §2.13.1, Amendment 4; `tests/run/formal_deflex.a68`).

So `PROC (STRING) INT` is `PROC ([] CHAR) INT`, and `FUT STRING` is `FUT [] CHAR`. The parameters of operators and the
constituents of unions are deflexed too.

#### Operators whose operands deflex to one mode

Operators on `[] STRING`, on `[] [] CHAR` and on `REF FLEX [] STRING`, or on a structure with a flexible field and on
the structure without it, are firmly related (RR 7.1.1.n). So

- two of them in one range are `E-ID-7`;
- two revealed by the modules of one revelation are `E-MOD-3`;
- one declared in an inner range hides the others outside, also one that a module reveals (RR 7.2.1.a).

#### Unions of modes that deflex to one

- A union of such modes is of one mode (`E-MODE-103`, rule s of RR 4.6.1).
- A name or a parameterless routine of one beside another is incestuous (`E-MODE-138`, RR 4.7.1.f),
  `UNION (REF FLEX [] INT, [] INT)` too.

#### Algol 68 Genie, and the tests

Algol 68 Genie agrees where it deflexes: rows of rows; it deflexes no structures.

The tests are `tests/run/deflex_hide.a68`, `deflex_unions.a68`, `fail_deflex_related.a68`, `fail_deflex_modules.a68` and
`fail_deflex_unions.a68`.

#### Operators that differ by reference layers

Foundation §2.13.5.1 lets the Report's independence and identification apply first, and they leave it nothing to find.

Two operators of one symbol whose operand tuples differ by reference layers alone are firmly related: a name is firmly
coerced to its value.

- In one range the pair is refused (`E-ID-7`, RR 7.1.1).
- Of two ranges the inner declaration hides the outer one (RR 7.2.1.a), which then is not a declaration the application
  could identify.

The text of the Foundation stands as it is. The tests are `tests/effects/rejected.a68` and
`tests/run/fail_hidden_operator.a68`.

### Transput

| Item | Specified | Implemented |
|---|---|---|
| RR 10.3.2.2.c, 10.3.3.2.a a real that is read | `string to l real`: the digits scaled by a power of ten | the correctly rounded value (below) |
| RR 10.3.5.1.a, 10.3.5.2.a a bits value under a bits pattern | through the integer of the size, which has no value for bits whose first bit is set | every value of the size is written and read; digits that denote more bits than the size has are a value error (`doc/transput/values.md`, "Bits values") |
| RR 10.3.2.1.a the union `number` | hidden from programs | provided under the indication `NUMBER` (below) |
| RR 10.3.6 binary transput of a text that was read in | the characters of a book; how a text outside becomes one is left open | the characters 10 and 12 end lines and pages of the book, and are characters for binary input and output (`doc/transput/values.md`, "Bytes that end a line or a page") |
| RR 10.3.2.1.g, 10.3.5.1.a a real written under a picture | `standardize` scales the number by powers of ten in its own arithmetic; `subfixed` adds half a unit in binary | the digits of the exact value (below) |
| RR 10.3.1.3 an event routine that yields true | below | asked again only where it changed the state of the file (below) |
| RR 10.3.5.b, 10.3.4.1.1.dd, gg a collection repeated no times | below | passed over (below) |
| RR 10.3.1.4.b, cc the sizes `establish` gives | `p` pages of `l` lines of `c` characters | as specified for a stream on the stand out channel and a named book on the stand back channel (below) |
| RR 10.3.1.5.i the logical end of a text whose last line has no newline, read as a stream | in that line, behind its last character | behind that line, as if it had its newline; for a format in the line (below) |
| RR 10.3.1.4 a file on the stand back channel | the Report's book, kept when the file is closed | a book in memory that lies in the file its identification names (below) |
| RR 10.3.1.6 `backspace`, `set char number` | the Report's book | in every kind of book; on an output stream in the line that is being written (below) |

#### The mode `NUMBER`

The standard environment provides `NUMBER`, the union of the integers and the reals of every size. `whole`, `fixed` and
`float` take it, and it stands in their modes where one of them is a value (Foundation §6.3).

It is an extension of PA/68's. A program's own declaration of the word hides it, as it hides any indication of the standard
environment (`tests/run/number_provided.a68`).

`simplout` and `simplin` (RR 10.3.2.2.a, b) are hidden, as in the Report.

#### A real that is read

The value is the correctly rounded one of the format read into (2, 4, 24, 53 and 64 significand bits, by the size),
rounded once.

That holds without a format and under one, and for a part of a complex number as for a real alone.

Beyond the largest value it is a value error, and the name keeps its value.

The first-stage reference engine reads `LONG REAL` in binary64 (`doc/transput.md`).

#### A real written under a picture

The digits are those of the exact value, rounded once, a tie away from zero, with an exponent frame and without.

An infinity or a value that is no number is a value error (`doc/transput/values.md`, "The digits of pictures").

#### An event routine that yields true

What follows where an event routine of a file (RR 10.3.1.3) yields TRUE:

| Case | The Report | PA/68 |
|---|---|---|
| the condition holds still | the routine is asked again while it holds (for ever where nothing changes) | asked again where it changed the state of the file and the condition holds; `F-event-not-mended` where it changed nothing |
| a format's end without another format | `undefined` | the condition is not asked again: `F-event-not-mended` where the routine gave the file no other format, whatever else it changed |
| a character on input that is not expected | `undefined` | `F-transput` for a suggestion that is not expected |

There is no count of calls (Foundation §3.8; `doc/transput/events.md`, "An event routine that changes nothing").

#### A format that begins again

A format that begins again and comes to its end for the same value with nothing of the file changed fails too, where the
Report calls the routine at every end (RR 10.3.5.b).

#### A collection repeated no times

By the remarks of the Report a collection is repeated n times (RR 10.3.4.1.1.gg), and a negative n is treated as 0
(RR 10.3.4.1.1.dd).

By the letter of `get next picture` (RR 10.3.5.b), which looks at the count behind the last picture alone, its pictures
are selected once.

PA/68 does as the remarks say. The collection is passed over, its pictures take no value, and its two insertions are
performed (`tests/transput/format_no_times.a68`; `doc/transput/formats.md`, "Collections of no times").

#### The sizes `establish` gives

A page ends behind its line `l`. Writing behind page `p` calls `on physical file end` (default: `F-transput`, "the book
has no page left (the physical file end)").

A size not above 0 is no bound, an extension of PA/68's. `create`, `open` and `associate` with a string have no bound.

A named book opened again in the same run has the bounds `establish` gave it. One established in another run has none.

The host file keeps the text, not the bounds: a difference from the Report's book (`doc/transput.md`).

#### The last line of a stream

A stream that is read takes a last line without a newline for a line like any other. `get`, `space`, `newline` and
`newpage` meet the logical end on the line behind it.

A format makes no newline (RR 10.3.3.2.c). Where the line-end routine has not mended the end of that line, a character
that the format asks for calls the routine for the logical end.

A book in memory has the logical end in the line, as the Report has it (`doc/transput/streams.md`, "A last line without
a newline").

#### A file on the stand back channel

The book is read at `open` and written at `flush`, `close` and `lock`. `scratch` writes nothing.

It is also written where the particular program ends with the file open, but not when the program fails, nor at the end
of a session (`doc/transput/files.md`, "Books on the stand back channel").

#### The line of an output stream

On an output stream the position steps back in the line that is being written, and not behind what has been written out.
`space` before the logical end steps forward in it and writes nothing.

The line is written out

- when the same file is read through any descriptor;
- before the standard input is read or anything goes to the standard error;
- at `close` and `flush`.

#### Behind what is written out

A step back behind it is `F-transput`, and so is what is put in the place of characters that are out.

A character 10 or 12 put before the end of the line takes the place of a character (`doc/transput/streams.md`, "The line
of an output stream").

### Undefined situations

| Item | Specified | Implemented |
|---|---|---|
| §7 storage nobody has written | the zero pattern of its mode | as specified on every engine (`tests/run/unwritten.a68`, `afresh.a68`, `fail_unwritten_name.a68`, `tests/ffi/unwritten.a68`) |
| §7 real exceptions | `trap` | as specified (`doc/floating.md`): every real result is tested in every engine; `--check=no-real` or `PR real exceptions ieee PR` selects `ieee` |
| §7 integral overflow | wrap-around; failure under the `overflow` check | as specified: the reference interpreter, the interactive engine and the sessions check by default, `pa68c` wraps unless `--check=overflow` |
| §7 a false `assert` | checked when the `assert` check is enabled | always checked; the check has no name (`spec/observability.md` O-10) |
| §7 `ROUND`, `ABS` of bits | away from zero; the negative integer | as specified on every engine (`tests/run/round.a68`, `wrap.a68`) |
| §7 `ENTIER` and `ROUND` beyond the integers, of an infinity or a NaN | as §7 says | as specified (`tests/run/round_ends.a68`, `fail_round_beyond.a68` and the other failures, `tests/fp/round_extended.a68`) |

### Floating point

| Item | Specified | Implemented |
|---|---|---|
| §9 NaNs | the same sign and payload on every engine | as specified on the compiled engines and in the reference engine's operations (below) |
| §9 conversions | correctly rounded | as specified (`doc/floating.md`): exact decimal expansions and correctly rounded denotations through `BIGNUM`; the stage-0 reference engine converts `LONG` denotations in binary64 |
| Foundation §9.1, operators with an integral operand | the Report's text at `SHORT`, the plain size and `LONG`; the exact integer at `SHORT SHORT` and `SHORT SHORT SHORT` | as specified, on every engine (below) |
| §9 `sqrt`, functions | correctly rounded, no folding | as specified (below) |

#### The integral operand, size by size

- At `SHORT SHORT` and `SHORT SHORT SHORT` the integer enters at its exact value.
- At `SHORT`, the plain size and `LONG` the integer is rounded to the format of its size first (a `SHORT INT` to
  binary32 before it is taken into binary64).

So `SHORT 1.0 + SHORT 16777217` is 16777216, and `SHORT 16777216.0 = SHORT 16777217` is `TRUE`.

#### `sqrt` and the functions

`sqrt` is the processor's or the C library's, which IEEE 754 has round correctly.

The others are PA/68's own text, one implementation per format on every engine but the reference interpreter of the
first stage, which takes the C library's (`doc/floating.md`).

The C path is compiled with `-ffp-contract=off`.

#### NaNs that the reference engine cannot hold

The reference engine holds every real in its widest format. It quiets a signalling NaN as it takes it from C: the
stage-0 engine a `SHORT REAL` one, the stage-1 engine every one.

So a signalling NaN that is only held stays one on the compiled engines alone.

- The stage-1 engine takes a `LONG REAL` NaN from C through a double, which loses the eleven lowest bits of its payload.
- The stage-0 engine has no x87 format (see "`LONG` reals in the reference engine").

#### `I` and `+*` of two reals

`I` and `+*` of two reals are the display `(a, b)` (rule s of RR 10.2.3.4), whose parts are the operands: a signalling
NaN stays one.

#### The tests of NaNs

- In `tests/run`: `nan_rule.a68`, `compl_rule.a68`, `compl_short.a68`, `compl_nan_ieee.a68`, `compl_ieee.a68`,
  `compl_nan_equal.a68`.
- In `tests/fp`: `long_nan.a68`, `compl_long_ieee.a68`, `nan_signalling.a68`, `compl_signalling.a68`.

### Devices

| Item | Implemented |
|---|---|
| libraries of devices (companion V §6) | OpenCL and CUDA |
| kinds of devices | those of every OpenCL platform, and CUDA's; simulated ones for the tests |
| work done on a device (companion V §5.1) | the operations of `ROWS` on `REAL` and `INT` rows, the sums of `PARALLEL`, bodies of `DPAR FOR`; a long loop is divided among several devices |

Companion V says behind its sections 5, 6 and 7 what of each is provided.

### Optimisation

| Item | Specified | Implemented |
|---|---|---|
| Foundation §7.1, §7.5 optimisation | semantics-preserving transformations only, selected explicitly | the IR optimiser `OPT` (`--opt`, `doc/ir.md`) |

The IR is the same for every engine and is verified after the pass. It is checked by the three-engine differential
with the `--opt` variant and by the native fixpoint.

The native backend's own rewrites change no semantics by construction.
