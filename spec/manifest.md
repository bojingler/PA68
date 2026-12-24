# PA/68 Baseline Manifest

**Manifest version:** 0.1 (draft). **Status:** companion to Foundation Specification Release 1.3.1 with its Amendments 1 to 7, §0.2.

This document records every choice that the Revised Report leaves to the implementation and
that the Foundation requires PA/68 to fix: the baseline text, lengths and precisions, the
character set, the hardware representation, the profiles, the selected alternatives, the
policies for Report-undefined situations, the memory model, the floating-point policy,
resource limits and external dependencies. Every item is part of the
compatibility contract (D131); what is not in release 1.0 is said to be so.

**Version increment rule (Foundation §0.4).** Changing a selected alternative (§6), a
length or precision (§2), the character set (§3), an undefined-situation policy (§7), the
inseparability width or default memory-model mode (§8), or the floating-point policy (§9) is
a compatibility-affecting change and requires a manifest version increment; the compilation
artifact records the manifest version it was produced under.

Reading conventions: RR = Revised Report in the edition of §1; "Foundation" = the Foundation
Specification; code is UPPER stropped; **shall**, **shall not**, **may** as in Foundation §0.8.

---

## 1. Normative baseline text

1.1 The base language is the *Revised Report on the Algorithmic Language ALGOL 68* in the
edition issued as a Supplement to ALGOL Bulletin 47, incorporating all errata authorised by
the ALGOL 68 Support Subcommittee of IFIP WG 2.1 up to the end of 1978. Reference copies:

* PDF: https://softwarepreservation.computerhistory.org/ALGOL/report/Algol68_revised_report-AB.pdf
* Chapter files: http://archive.computerhistory.org/resources/text/algol/algol_bulletin/AS47/INDEX.HTM

1.2 Additional errata adopted after 1978: **none.** Any later erratum adopted shall be listed
here individually with its source and the RR clause it amends.

1.3 Where this manifest or the Foundation summarizes Report semantics, the Report remains
authoritative (Foundation §0.2).

---

## 2. Lengths and precisions (Foundation §0.2; decision D29, replacing D4)

**Platform principle.** `INT`, `REAL`, `COMPL` and `BITS` are the platform's natural word and
floating-point format: on x86-64 Linux, the only target today, a 64-bit two's complement
word, IEEE 754 binary64, two binary64 and a 64-bit word. The shorter and longer modes are
fixed around them so that every machine format from 8 to 128 bits has a mode; a port to
another platform keeps the shape of the ladder and restates the widths. The Report's
`LONG`/`SHORT` scheme is a weak point inherited from the machines of its time; the foreign
interface (companion F §3.3) therefore also offers the same modes under fixed-width names
(`INT8` … `INT128`, `BITS8` … `BITS128`, `REAL4`, `REAL8`, `REAL32`, `REAL64`, `REAL80`) as
platform modes.

### 2.1 Integral modes

| Mode | Representation | `L max int` |
|---|---|---|
| `SHORT SHORT SHORT INT` | 8-bit two's complement | 127 |
| `SHORT SHORT INT` | 16-bit two's complement | 32767 |
| `SHORT INT` | 32-bit two's complement | 2147483647 |
| `INT` | 64-bit two's complement (the platform word) | 9223372036854775807 |
| `LONG INT` | 128-bit two's complement | 170141183460469231731687303715884105727 |
| `LONG LONG INT` | the same values as `LONG INT` (RR 2.1.3.1.d: lengths beyond `int lengths` repeat the last) | as `LONG INT` |

`int lengths` = 2 (`INT`, `LONG INT`); `int shorths` = 4 (`INT`, `SHORT INT`, `SHORT SHORT
INT`, `SHORT SHORT SHORT INT`). `LONG LONG INT` is a distinct mode with the values of `LONG
INT`, so that the README's `LONG LONG INT` is the 128-bit integer; `LENG` between them is the
identity on the value.

The minimum value of each two's complement mode is −`L max int` − 1; its use is permitted.
Arithmetic wraps around (§7, decision D27).

### 2.2 Bits and bytes

| Mode | `L bits width` | Representation |
|---|---|---|
| `SHORT SHORT SHORT BITS` | 8 | unsigned 8-bit word |
| `SHORT SHORT BITS` | 16 | unsigned 16-bit word |
| `SHORT BITS` | 32 | unsigned 32-bit word |
| `BITS` | 64 | unsigned 64-bit word (the platform word) |
| `LONG BITS` | 128 | unsigned 128-bit word (two 64-bit words) |
| `LONG LONG BITS` | 128 | the same values as `LONG BITS` |

`bits lengths` = 2, `bits shorths` = 4; `L bits width` = the width of the integral mode of
the same length, so that `BIN` is total on non-negative values and `ABS` is total on bits
(§7: `ABS` of a word with its first bit set is the negative integer with that pattern). `BIN`
applied to a negative integral value is Report-undefined; PA/68 yields the two's complement
pattern (the low-order bits of the mathematical value modulo 2^width, not promised to Report
programs; see §7).

| Mode | `L bytes width` (characters) |
|---|---|
| `SHORT SHORT BYTES` | 8 |
| `SHORT BYTES` | 16 |
| `BYTES` | 32 |
| `LONG BYTES` | 64 |
| `LONG LONG BYTES` | 128 |

`bytes lengths` = 3, `bytes shorths` = 3. A byte in the sense of RR 10.2.2 is one `CHAR`
(§3); a `BYTES` value therefore holds 32 characters of 4 bytes each. `L BYTES` is the structure
of RR 10.2.2.h: one field, a row `[1 : L bytes width] CHAR`, behind a selector no program can
write (decision D54). A value widens to that row in a strong position (RR 6.5.1.d) and is
straightened to it in transput (RR 10.3.2.3); the operations are those of RR 10.2.3.9. Further
`LONG`s name `LONG LONG BYTES`, further `SHORT`s `SHORT SHORT BYTES`. A string longer than
`L bytes width` handed to `L bytes pack`, which RR 10.2.3.9.c leaves undefined, and a place
outside 1 to `L bytes width` in `ELEM` are `bounds` failures (§7).

### 2.3 Real modes

| Mode | Format | `L max real` | `L small real` |
|---|---|---|---|
| `SHORT SHORT SHORT REAL` | FP4 E2M1, the element format of OCP MXFP4 and of NVIDIA NVFP4: 1 sign bit, 2 exponent bits with bias 1, 1 significand bit, no infinities or NaN; the values are ±0, ±0.5, ±1, ±1.5, ±2, ±3, ±4, ±6; a scalar occupies one byte, packing two to a byte and the block scales (E8M0 per 32 elements in MXFP4, E4M3 per 16 in NVFP4) belong to rows and arrive with the GPU extension | 6 | 0.5 (2^−1) |
| `SHORT SHORT REAL` | FP8 E4M3, the OCP Microscaling (MX) element format: 1 sign bit, 4 exponent bits with bias 7, 3 significand bits, subnormals, no infinities, one NaN pattern (S.1111.111) | 448 | 0.125 (2^−3) |
| `SHORT REAL` | IEEE 754 binary32 | 3.4028234663852886e38 | 1.1920928955078125e−7 (2^−23) |
| `REAL` | IEEE 754 binary64 (the platform format) | 1.7976931348623157e308 | 2.220446049250313e−16 (2^−52) |
| `LONG REAL` | x87 80-bit extended (FP80): 64-bit significand with an explicit integer bit, 15-bit exponent | 1.18973149535723176502e4932 | 1.0842021724855044340e−19 (2^−63) |
| `LONG LONG REAL` | the same values as `LONG REAL` | as `LONG REAL` | as `LONG REAL` |

`real lengths` = 2 (`REAL`, `LONG REAL`); `real shorths` = 4 (`REAL`, `SHORT REAL`, `SHORT
SHORT REAL`, `SHORT SHORT SHORT REAL`); the real ladder has no 16-bit level (a binary16 or
bfloat16 mode, if ever wanted, is an extension-library mode, since the `SHORT` levels are
taken). `L COMPL` is two `L REAL`. Arithmetic on the three `SHORT` real modes is performed in
binary64 and rounded to the format after every operation (round to nearest, ties to even),
which gives the correctly rounded result for the format and the same bits in every engine
(Foundation §5.12.3); `LONG REAL` arithmetic uses the x87 extended format directly. (D128) The reference interpreter
on a host whose `long double` is wider than the x87 format (binary128: the browser's, built for WebAssembly,
`doc/web.md`) has no `LONG REAL`: a program fails with `F-implementation` at the first instruction of its own text
that makes, holds or takes a `LONG` or `LONG LONG` real or complex number, a call of a random
generator of those sizes included. A result
beyond `L max real` in magnitude in a format without infinities (FP8 beyond 448, FP4 beyond
6) is a real overflow (§7); the FP8 NaN pattern is the undefined value of that mode, FP4 has
none.
`L small real` is the smallest `L REAL` x such that 1 + x ≠ 1 (RR 10.2.1), which for a binary
format with S significand bits (the implicit bit counted) is 2^(1−S).

**Widening (Foundation §9.1).** Widening is total at `SHORT`, at the plain size, at `LONG` and at `LONG LONG`: every integer of the size rounds to a value of its real format (the largest `SHORT INT` to 2^31, the largest `INT` to 2^63, the largest `LONG INT` to 2^127). It is not total at `SHORT SHORT`, where only the integers from −464 to 464 round to a value of FP8 and 109 of the 65,536 are values of it, nor at `SHORT SHORT SHORT`, where only the integers from −6 to 6 round to a value of FP4 and 11 of the 256 are values of it.

An operator that widens an integral operand (RR 10.2.3.3.o, 10.2.3.5.a to d, 10.2.3.7.p, r, u, w, 10.2.3.11.n, o) follows Foundation §9.1. At `SHORT` the integer is rounded to binary32 first, as at the plain size it is rounded to binary64 and at `LONG` to the x87 format. At `SHORT SHORT` and `SHORT SHORT SHORT` it enters the binary64 computation at its exact value, and the result is rounded to the format once. That is the exact result rounded once for every pair of operands: the sums, differences and products of a value of FP8 and a 16-bit integer are exact in binary64, and no quotient, of such a pair or of two 16-bit integers, is rounded by binary64 onto a rounding boundary of FP8 that it does not lie on; the same holds for FP4 and the 8-bit integers.

### 2.4 Environment enquiries derived from this section

`L max int`, `L max real`, `L small real`, `L bits width`, `L bytes width` have the values of
the tables above for every length. `L int width`, `L real width`, `L exp width` are the
decimal widths implied by them (RR 10.2.1): `short short short int width` = 3, `short short
int width` = 5, `short int width` = 10, `int width` = 19, `long int width` = `long long int
width` = 39; `short short short real width` = 1, `short short short exp width` = 1; `short
short real width` = 1, `short short exp width` = 1; `short real width` = 7, `short exp width` = 2; `real width`
= 15, `exp width` = 3; `long real width` = `long long real width` = 19, `long exp width` =
`long long exp width` = 4.

### 2.5 Inseparability of wide values (Foundation §4.4.2)

Every elementary value whose representation exceeds the inseparability width W = 64 (§8)
(`LONG INT`, `LONG LONG INT`, `LONG BITS`, `LONG LONG BITS`, `LONG REAL`, `LONG LONG REAL`)
is stored in a name as a single pointer to an immutable record, so
that assignment to and dereferencing of such a name are inseparable actions. I1 of
Foundation §4.4.2 therefore holds for every size, and no torn wide value is observable.
Records are shared freely because they are never mutated; copying a value copies the
pointer. (Whether a 16-byte aligned 128-bit store can be used instead is a backend question
of Milestone C; the semantic requirement is only that no torn value is observable.)

`BYTES` is not elementary in this sense: it is the Report's structure (§2.2), and the
assignment of its row follows the rule of Foundation §4.4.2 for structured and multiple values.
The present engines elaborate the constituents of a parallel clause as fibers that switch only
at the semaphore operations and at the clause's boundaries (`doc/cabi.md`), so no partly
assigned `BYTES` value is observable in them; an engine that ran constituents on several
threads would have to keep the row behind one pointer, as this section says of the wide numbers.

### 2.6 Sizes beyond these (decision D103)

The sizes above are all PA/68 provides: `INT`, `REAL`, `COMPL` and `BITS` from `SHORT SHORT SHORT` to `LONG LONG`,
`BYTES` from `SHORT SHORT` to `LONG LONG`; the target records them (`longest`, `shortest`, `longest_bytes`,
`shortest_bytes` of `src/backend/targets.a68`). The Report leaves the number of sizes to the implementation (RR
2.1.3.1.d, 10.1.3 Step 5) and has no coercion that changes a size (RR 6.1.1, 6.5.1.a). A declarer or a denotation
with more `LONG`s or `SHORT`s is refused at compile time (`E-SYN-61`, the parser's), wherever it stands: a
declaration, a cast, a generator, a formal declarer, a union's constituent, a mode declaration, a field, a row. With
the switch `--fold-sizes` every tool reads such a size as the longest or the shortest, one mode with it (`LONG LONG
LONG INT` is `LONG LONG INT`, `SHORT SHORT SHORT BYTES` is `SHORT SHORT BYTES`), in the program and in every unit it
reads, as Algol 68 Genie does. The switch makes no operator: `LENG` of a `LONG LONG` value and `SHORTEN` of a `SHORT
SHORT SHORT` one stay without a declaration (their yields in the Report are sizes beyond), and an operator takes
operands of one length (decision D102). Identifiers such as `long long long max int` are tags and are not folded.

---

## 3. Characters (decision D5)

3.1 `CHAR` is a Unicode scalar value (code points 0 to 1114111 excluding the surrogate
range 55296 to 57343), stored as a 32-bit unit (UCS-4). `max abs char` = 1114111. `ABS` and
`REPR` are the code-point mapping; `REPR` of an integer outside the scalar-value range is
Report-undefined and fails with class `undefined value` (§7).

3.2 Standard characters (RR 10.2.1): `null character` = `REPR 0`; `blank` = `REPR 32`;
`flip` = `"T"`; `flop` = `"F"`; `errorchar` = `"*"`.

3.3 Source files are UTF-8 without byte-order mark; a malformed sequence is a lexical error (`E-LEX-100`) wherever
it stands, in a comment, a pragmat, a string, a format text and the prose of a Markdown source too. The tools read such
a sequence as the replacement character U+FFFD (the Unicode Standard's substitution of maximal subparts, at every stage),
so the replacement character itself does not stand in a source either (D122): in a string or a character denotation
it is written as the string break `'(uFFFD)`.
Transput of `CHAR` values on external text files is UTF-8, on every channel: there is one
conversion key (`spec/conformance.md` section 4).

3.4 **String breaks.** Inside string and character denotations the apostrophe is the
escape character, as the Standard Hardware Representation requires. Recognised breaks:

| Break | Meaning |
|---|---|
| `''` | apostrophe |
| `'n` | newline (`REPR 10`) |
| `'t` | tab (`REPR 9`) |
| `'r` | carriage return (`REPR 13`) |
| `'f` | form feed (`REPR 12`) |
| `'(` codes `)` | the listed characters; each code is `u` followed by four hexadecimal digits or `U` followed by eight; codes are separated by commas; blanks are allowed around codes |

A code outside the scalar-value range is a lexical error. Two consecutive quote symbols
inside a denotation denote one quote symbol. A denotation shall not extend over a line end.
A denotation with exactly one string item is a character denotation (RR 8.1.4.1); any other
number of items yields a row-of-character denotation (RR 8.3).

---

## 4. Hardware representation

This section records the representation the PA/68 lexer implements. The reference language
of RR 9.4 is the model; deviations are marked.

4.1 **Worthy characters.** Letters `a`–`z`, `A`–`Z`, digits, space, tab, carriage return,
newline, and `" # $ % & ' ( ) * + , - . / : ; < = > @ [ \ ] ^ _ | ! ? ~ { }`, plus the cent sign
(U+00A2) as a comment symbol and U+23E8 (⏨) as an exponent mark. Any other character
outside comments and denotations is a lexical error (`E-LEX-100`). Base characters are the
Unicode code points of these characters.

4.2 **Stropping regimes.** UPPER stropping is the default: a bold word begins with an
upper-case letter and continues with letters of either case, digits and underscores; its
identity is its letters and digits folded to upper case (decision D24: `Node`, `LexResult`
and `LEXRESULT` are one indicant, `Begin` is `BEGIN`). Tags begin with a lower-case letter.
The house convention writes reserved words, standard indicants and operators in capitals,
declared type names capitalised, and tags in lower case with digits and underscores
(`max_value`). POINT stropping (`.BEGIN`) is accepted by option: every tool reads the program so
with `--point` (decision D97; the units given and the modules found are read in UPPER stropping);
in POINT stropping tags may use either case and are folded to lower case. The GNU "SUPPER" regime (lower-case reserved words, including the
standard-prelude mode indications `STRING`, `COMPL`, `BITS`, `BYTES`, `SEMA`, `FILE`,
`CHANNEL`, `FORMAT`; bold tags with an initial capital) is accepted as a compatibility regime
for ga68 sources only; it is not part of either PA/68 profile. RES stropping is not in
release 1.0.

4.3 **Typographical display features.** Spaces, tabs, carriage returns and newlines may
appear between any two symbols. Inside a tag they are insignificant: `rec db query`,
`recdbquery` and a tag broken over a line end denote the same tag. Underscores inside a tag
are stropping, not content (`foo_bar` is `foobar`); a tag shall not begin with an
underscore. A comment terminates a tag. Inside a numeral, spaces and tabs may separate its
symbols (`1 000`, `1 e 5`, `16r ff`); newlines may not. Bold words contain
no display features: a bold word ends at the first character that is not a letter, digit or
underscore, so `INTi` is the indicant `INTI` and not `INT i`; digits after the first bold
letter are bold digits; underscores inside a bold word are ignored.

4.4 **Comments and pragmats.** Comment forms: `# … #`, `¢ … ¢`, `CO … CO`, `COMMENT …
COMMENT` and `{ … }`; a comment ends at the next occurrence of its own opening symbol and
does not nest, except that `{ … }` nests and skips string denotations inside it. A bold
comment symbol closes a comment only when it is a bold word of the regime (`co` in UPPER
stropping is a tag). Pragmat forms: `PR … PR`, `PRAGMAT … PRAGMAT`. Unknown pragmats are
diagnosed, not ignored: by the warning `W-pragmat`, and passed over (decision D96; `doc/options.md`
names the six that are read).

4.5 **Denotations.** Real denotations have the forms of RR 8.1.2 with exponent marks `e`,
`E`, `\` or `⏨`; a point requires a following digit (`.5` is a denotation, `5.` is not).
Bits denotations use the radices 2, 4, 8 and 16 with the radix digits `0`–`9` and `a`–`f`
(lower case, since upper-case letters are bold). `LONG` and `SHORT` prefixes are separate
symbols.

4.6 **Operators (RR 9.4.2.1).** Monads are `% ^ & + - ~ ! ?`; nomads are `> < / = *`. A
dyadic operator is a monad or nomad, optionally followed by one nomad, optionally followed
by `:=` or `=:`. A monadic operator is a monad optionally followed by a nomad. `=` alone is
the equals symbol; `:=`, `:=:` and `:/=:` are not operators. The bold alternatives `IS`,
`ISNT` and `AT` (`@`) are recognised. The standard prelude declares every operator of RR 10.2.3 and 10.2.4
in the representations of its symbols that are worthy characters or bold words (`&` and `AND`, `~` and
`NOT`, `/=` and `NE`, `%*` and `MOD`, `+*` and `I`, ...), and `^` as PA/68's own spelling of the up symbol
beside `**` and `UP` (or `UP` and `SHL` for bits) wherever the Report declares that symbol (10.2.3.3.p,
10.2.3.5.g, 10.2.3.7.t, 10.2.3.8.g; X166, `make check-operators`). An operator takes operands of one
length, as the Report declares it: `LONG INT` times `INT` is no formula, nor `LONG INT` plus `LONG LONG INT`,
although the platform represents the two alike (decision D102).

4.7 **gnu-compatibility mode.** Only when explicitly enabled, and never under either PA/68
profile, the lexer additionally accepts: radix-10 bits denotations, nestable `NOTE … ETON`
comments, `'` as a brief `OF`, `\` followed by a line end as a continuation inside a string
denotation, and bold words without digits (`4I5` is `4 I 5`), except for the fixed-width names
of §2 (`INT32`, `BITS8`, `REAL80`), which keep their digits in every mode. These exist to lex the
GNU Algol 68 test corpus and are not representation choices of PA/68.

4.8 **Markdown documents (decision D25).** A unit whose file name ends in `.a68.md`, or whose
first line is three backquotes followed by `markdown`, is a Markdown document. Text outside
fenced code blocks is comment. A fence is a line of up to three blanks and three backquotes;
a block whose info string is empty or begins with `a68`, `algol68` or `pa68` is program text,
a block with any other info string is comment. Inside program text the word between two
`**` is a bold word (`**begin**` is `BEGIN`, folded as in 4.2) when the opening `**` follows
no letter, digit or closing bracket and the closing `**` follows the word at once; every
other `**` is the operator. Fences inside a format text or a string denotation are not
recognised; literate programs keep such texts on one line.

---

## 5. Profiles (Foundation §0.3, §1.7)

5.1 The command line chooses the profile (decision D88): a program is read in the Report profile when
the tool is given `--report` (`doc/options.md`), in the extended profile otherwise. Only the program has
a profile: the units of the standard environment, the modules given with `--prelude` and the modules
found (`spec/modules.md` §6) are PA/68 texts of the extended profile. The pragmat
`PR profile report PR` or `PR profile extended PR` is passed over with the warning `W-pragmat`, which
names `--report`.

5.2 In the extended profile the bold words `DPAR`, `ASYNC`, `AWAIT`, `SNAPSHOT`, `FUT`,
`PURE` and `VEC` are reserved (Foundation §1.7, `spec/vec.md`), and those of the module facility, `MODULE`, `DEF`, `FED`,
`PUB`, `ACCESS`, `NEST` and `POSTLUDE` (`spec/modules.md` §2). In the Report profile none of them is
reserved: they are ordinary indications, and the module facility is disabled (`spec/modules.md` §1),
so a program of the Report profile accesses no module. A declaration of one of the words in the
extended profile as a mode indication, an operator or a priority is `E-SYN-53` (`E-MOD-1` for a
word of the module facility), and the message names `--report`.

5.3 The compiler records the profile in its text: a line `/* pa68 profile: report */` (C) or
`# pa68 profile: report` (assembly) behind the lines of the link pragmats; a text without it is of the
extended profile. No word of 5.2 is imported from a module (Foundation §1.7, Amendment 6): a module is
extended-profile text (Foundation §0.3) and cannot declare one. A program of the Report profile that
accesses modules (`spec/modules.md` §4.5) does not arise while the facility is disabled there (5.2).

5.4 What the Report profile leaves as it is: the comment form `{ … }` and Markdown documents (4.4,
4.8), which no Report program contains outside its comments and denotations (Foundation §1.1 gives
additional comment forms to the extended profile; taking them in the Report profile changes the
meaning of no Report program); the identifiers and operators of the standard environment, PA/68's
additions among them, which a program's own declarations hide as they hide the Report's; and the
regimes `--gnu` and `--supper` (4.2, 4.7), which belong to neither profile and combine with
`--report`.

---

## 6. Selected alternatives (Foundation §0.4, §4.1)

Each entry resolves a Report-permitted alternative in an observable way. Each is stable:
changing it requires a manifest version increment. The compiler may deviate from a selected
order only where it proves under Foundation §6.5 that the deviation is unobservable.

| Id | Report alternative | PA/68 selection |
|---|---|---|
| S1 | order of elaboration of the constituents of a non-parallel collateral clause (RR 3.3) | source order |
| S2 | order of the units of row and structure displays (RR 3.3.1) | source order |
| S3 | order of the operands of a formula (RR 5.4.2) | left operand before right operand |
| S4 | order of the primary and the actual parameters of a call (RR 5.4.3) | the primary first, then the parameters in source order (since X161, decision D94; an identifier of a value that is not coerced and whose declaration is surely elaborated is loaded at the call, where its place cannot be told) |
| S5 | order of the destination and the source of an assignation (RR 5.2.1.2) | destination first, then source |
| S6 | order of the `FROM`, `BY` and `TO` units of a loop (RR 3.5) | `FROM`, `BY`, `TO`; each elaborated once before the first iteration |
| S7 | order of the bounds in an actual declarer and of the indexers of a slice (RR 4.6, 5.3.2) | source order |
| S8 | order of the operands of an identity relation (RR 5.2.2) | left before right |
| S9 | elaboration of the declarations and units of a collateral declaration (`INT a = 1, b = 2`) | source order |
| S10 | the result of `+`, `-`, `*`, `/` and their assigning forms with a real or a complex and an integral operand, and of `/` with two integral operands, at `SHORT SHORT` and `SHORT SHORT SHORT`, where an integral operand rounds to a value of the format and does not equal it (RR 10.2.3.3.o, 10.2.3.5.a, b, 10.2.3.7.p, r, 10.2.3.11.n, o; RR 2.1.3.1.e leaves the deviation of real arithmetic undefined) | the integral operand at its exact value and the exact result rounded once to the format (Foundation §9.1): `SHORT SHORT 0.5 + SHORT SHORT 17` is 18 |

The sentence under the table’s heading about deviating from a selected order does not apply to S10: it selects a value, not an order.

`PAR` clauses are not covered: their constituents require concurrent progress (Foundation
§4.2). Programs whose outcome depends on concurrent progress of S1 constituents are category
4 (Foundation §4.1).

---

## 7. Report-undefined situations (Foundation §0.7, §8.8)

| Situation | Detection | Policy | Failure class |
|---|---|---|---|
| scope violation not excluded statically | dynamic scope check at ascription, assignation and routine or name publication | program failure | `scope` |
| subscript or trimmer outside the bounds | dynamic check unless proven unnecessary | program failure | `bounds` |
| a place outside 1 to `L bits width` in `ELEM` of bits, which RR 10.2.3.8.k has as a subscript of the row of its truth values | dynamic check (part of the `bounds` check, on every engine) | program failure at the formula; with `--check=no-bounds` the formula yields `FALSE` | `bounds` |
| a place outside 1 to `L bytes width` in `ELEM` of bytes (RR 10.2.3.9.b); a string longer than `L bytes width` in `L bytes pack` (RR 10.2.3.9.c) | dynamic check (part of the `bounds` check, on every engine) | program failure; with `--check=no-bounds` the null character, and the bytes of the first `L bytes width` characters | `bounds` |
| more than `L bits width` truth values in `L bits pack` (RR 10.2.3.8.l) | dynamic check (part of the `bounds` check, on every engine) | program failure at the call; with `--check=no-bounds` the bits of the last `L bits width` truth values | `bounds` |
| row assignation with mismatching bounds to a non-flexible name | dynamic check (part of the `bounds` check, D28: always in the reference engine, in compiled code unless `--check=no-bounds`) | program failure | `bounds` |
| integral overflow (any size) | **not undefined in PA/68** (D27): the result is the two's complement wrap-around of the mathematical result; the `overflow` check (`--check=overflow`, on by default only in the reference engine) reports a wrap as a failure for debugging | defined result; failure under the check | `integral overflow` |
| `SHORTEN` of an integral value that the shorter size cannot hold (RR 10.2.3.3.r: "if it exists") | none, or the `overflow` check | as an integral overflow (D27): the low-order bits of the two's complement value (`SHORTEN` of 2^63 as a `LONG INT` is the least `INT`); under the check "the result does not fit its size" at the formula, on every engine (X181), the words of every narrowing of a result to a shorter size; an operation whose result overflows the 64-bit word before any narrowing keeps its own message (`**` of a `SHORT` size: "integral overflow in *"). `SHORTEN` of bits is always defined (RR 10.2.3.8.o: the last bits), `LONG LONG` to `LONG` is the identity on the value, and a real beyond the shorter format is a real overflow (below) | `integral overflow` |
| `ABS` of a `BITS` value whose first bit is set (RR 10.2.3.8.i leaves the integer undefined) | none | the negative integer with the same bit pattern (D27) | — |
| `ROUND` of a value halfway between two integers (RR 10.2.3.4.k leaves the choice open) | none | away from zero: `ROUND 2.5` = 3, `ROUND -2.5` = -3 (D26) | — |
| `ENTIER` and `ROUND` of a real whose integer the result's size cannot hold, or of an infinity or a NaN (RR 10.2.3.4.p: "if one exists"; r counts an integer up to the real, which overflows, and yields 0 on a NaN) | none, or the `overflow` check | as an integral overflow (D27, as `SHORTEN` of an integer since X181): the low-order bits of the two's complement of the integer, worked out exactly from the value the real holds (`ENTIER 2.0e19` is 1553255926290448384, `ENTIER -9223372036854777856.0` is 9223372036854773760), 0 for an infinity and a NaN; under the check "the result does not fit its size" at the formula, on every engine (X187). The real check plays no part. Within the integers the result is the exact floor or the integer next to the real, a half away from zero, on every engine and at every size (`ROUND -0.49999999999999994` is 0) | `integral overflow` |
| real overflow, invalid operation, also in a part of a complex result (§9) | IEEE flags | default `trap`: program failure; option `ieee` (§9): infinities and NaNs propagate | `real exception` |
| an integral operand of an operator that widens it (RR 10.2.3.3.o, 10.2.3.5.a to d, 10.2.3.7.p, r, u, w, 10.2.3.11.n, o) that no real of its size is close to: beyond ±464 at `SHORT SHORT`, beyond ±6 at `SHORT SHORT SHORT` (RR 2.1.3.1.e assumes that every integer has one) | none needed | the operand is taken at its exact value (Foundation §9.1): an arithmetic operator yields the exact result rounded once, and a result beyond the format is a real overflow as any other; a comparison yields the exact relation and is no failure. The same integer widened in any other position (the coercion of RR 6.5, a cast among them; `I` and `+*`, RR 10.2.3.3.u, 10.2.3.5.e, f) is a real overflow, as before | `real exception` for a result beyond the format; none for a comparison |
| real or complex division by zero (a complex divisor whose norm is zero, also by underflow); a real or complex number to a negative integral power whose power is zero, or has the norm zero (the base zero, or the product of the factors below the smallest value of the format it is computed in), which the Report divides 1 by (RR 10.2.3.5.g, 10.2.3.7.t; X221); zero to a negative real power (IEEE 754's pow signals division by zero there; X221) | IEEE flags | default `trap`: program failure; option `ieee` (§9): infinities and NaNs propagate | `division by zero` (decision D95: one failure for every division by zero) |
| integral division by zero (`%`, `%*`, `MOD`, `OVER`) | check | program failure | `division by zero` |
| dereferencing `NIL` | check unless proven unnecessary | program failure | `nil dereference` |
| use of an undefined value where detected (`SKIP`-initialised storage, `REPR` out of range, an integer raised to a negative power (RR 10.2.3.3.p), invalid `CHAR` in transput, the call of a routine nobody assigned, `AWAIT` of a future that nobody gave a computation, which is completed with an undefined value, Foundation §2.13.6, X227) | where the representation allows detection; storage generated inside deterministic bodies is initialised to all-zero bits (Foundation §5.12.2) | program failure | `undefined value` |
| an identifier, an operator, a module declared in a range or a mode whose bound is a routine of its own applied before its declaration is elaborated (RR 4.8.2.b: no value is accessed; D80 as the owner extended it, X153), also through the declarer of a mode, elaborated where the mode is applied (RR 4.6.2.c, X186) | the compiler warns where a phrase reaches the application through calls (`W-before`); a declaration that may be applied early has a mark, set where its serial clause begins and behind it, which the application tests (D80, X140); a declaration of an input of a session that a jump of the input passes over is tested also where a later input applies it (X202; a module's prelude defines no label: Foundation §4.10) | program failure at the application, on every engine with and without the optimiser, naming what is applied (X153) | `undefined value` |
| `BIN` of a negative integral value (RR 10.2.3.8.l leaves it undefined) | none | yields the two's complement pattern of the width (not promised to Report programs) | — |
| every live logical task blocked on semaphores with no pending transput, future or external event, a living durable callback among the sources of external events (Foundation §4.3, Amendment 3), assessed only while no failure has occurred (Amendment 1) | runtime | program failure naming the blocked positions | `deadlock` |
| failures in several constituents before their termination, of one parallel clause or of several, or at once on several workers (Foundation §4.3, Amendment 1) | runtime | exactly one is the program failure, the first the runtime detects, and termination is not deferred to choose; the others are discarded and not reported; a failure excludes `deadlock` | the class of the failure taken |
| a jump to a label of a clause that is no longer being elaborated (RR 5.4.4.2 terminates the elaboration of the label's series and continues it from the label, which presupposes that it is being elaborated): while the postludes behind a jump to `fin` or a stop that revokes are elaborated, a jump into a clause of the particular program, which the jump to `fin` has left; a jump from a constituent of a parallel clause into a clause that another constituent elaborates, which the jump terminates and in whose place it would continue, giving the jumping constituent no end (decision D127: the owner agreed with the orchestrator's option, the rule for a jump out of a callback whose target belongs to another task) (X242) | at the jump, before anything is left (D127) | program failure, on the jumping task's path; the message names where the routine the jump stands in was set (the setter's call, where the jump is made within a call of a routine a file keeps; else the routine text: D127) | `scope` |
| zero step in `DPAR FOR` (Foundation §5.6) | runtime | failure of the deterministic body | `loop step` |
| an event routine of a file (RR 10.3.1.3) that yields TRUE where the condition it was called for holds again at the same position (the Report asks it again for ever: RR 10.3.1.6.e to g, 10.3.3.1.a, 10.3.3.2.c), and a format-end routine that yields TRUE and gives the file no other format (the Report calls undefined: 10.3.5.b) | the state of the file taken before the routine and compared where the condition is asked again: its view by what it holds (event routines, terminator), position, logical end, what was written, the character and the binary mood, the format and the place reached in it (the position and the turns left in every format that is open; a picture taken ahead by a transput of no values is not reached); the end of a stream that is read asked of its descriptor again first; for the format end, whether the file has another format | program failure where nothing of the file has changed (decision D118), and at a format end without another format, whatever else has changed, at the program's call of the transput or layout routine during which the event arose, the message naming the position in the file (Foundation 3.8); elsewhere a routine that changed something goes on as the Report says; the value-error routine is not asked again, nor the routine for character errors on input, whose suggestion, where it is not expected, is the Report's undefined (RR 10.3.3.2.a: `F-transput`); no count of calls; but for the format end, which the Report leaves undefined there, a documented departure (Foundation §0.4, §0.7) | `event not mended` |
| a format that begins again, because the routine for `on format end` yields FALSE or there is none, and comes to its end once more while the same value waits for a picture (the Report calls the routine at every end: RR 10.3.5.b) | the state of the file as in the row above, taken before the routine is called and compared at the next end, for each value that waits | program failure where nothing of the file has changed, without another call; what was read is no change, nor is a variable of the program on which a replicator depends; a value that is transput, also one that takes no room, and a jump end the comparison; the second documented departure (Foundation §0.4, §0.7, §3.8, Amendment 7) | `event not mended` |
| a character transput under a format where its line has ended and the line-end routine has not mended it (RR 10.3.3.1.b, 10.3.3.2.b: `put char`, `get char`; `check pos` calls the routine and makes no newline of its own, 10.3.3.2.c, 10.3.1.6.dd) | at the character | program failure: "writing beyond the end of the line", "reading beyond the end of the line" (X236; until X236 a character written so went behind the end of its line); a routine that makes a newline mends the line, whatever it yields (`doc/transput.md`) | `transput` |
| a comparison of a real or a complex number with an integer of its size that rounds to it and does not equal it, at `SHORT SHORT` and `SHORT SHORT SHORT` (the Report compares with the integer widened and finds the two equal: RR 10.2.3.5.c, d, 10.2.3.7.u, w) | none needed | the exact relation (Foundation §9.1), the documented departure of Foundation §0.4: `SHORT SHORT 448.0 = SHORT SHORT 463` is `FALSE`, and `SHORT SHORT 448.0 = SHORT SHORT REAL (SHORT SHORT 463)` is `TRUE` | none |
| stack, heap, task, file or channel exhaustion (§10) | runtime, where practicable | controlled failure: of the task whose stack ended, where the runtime can unwind it (D115), else of the program | `resource exhaustion` |
| a false `assert` contract (observability companion O-4.3) | runtime, when the `assert` check is enabled | program failure | `assertion` |
| internal inconsistency detected by the runtime | runtime | program failure | `implementation` |

A program failure terminates all logical tasks, completes pending output on the standard
files and emits the diagnostic (Foundation §8.8). Programs reaching any of these situations
are category 4 or 5 (Foundation §10.4) and obtain no compatibility guarantee.

**The scope of a heap name (decision D63).** A name made by a heap generator has the scope of the
environ of the particular program's label layer (RR 5.2.3.2.a, Case B). That environ is older than
every range of the program, the outermost one included: the serial clause of the program
establishes an environ of its own when it declares (RR 3.2.2.b). A routine text that uses a
declaration of the outermost range, and a name of a variable declared there, are therefore newer
than a heap name, and assigning one of them to a heap name is a scope violation:

```
BEGIN INT base := 40;
      HEAP PROC (INT) INT p := (INT k) INT: base + k;   # failure: scope #
      SKIP
END
```

The Report leaves the situation undefined. The outermost range lives as long as the program, so an
implementation could take it for as old as the heap, and others run such programs (Algol 68 Genie
does; two programs of the MC ALGOL 68 Test Set expect it). PA/68 keeps the letter: the program
fails with class `scope`, as for any other range. A routine text that uses nothing of the
program's ranges has the primal scope and may be assigned to a heap name; so may a value, and a
name that is itself made by a heap generator.

**The environ of parameters and operands, and what a call yields.** The actual parameters of a
call and the operands of a formula are elaborated in an environ of their own, established around
that of the call, and what the call yields may not be newer in scope than the environ around
(RR 5.4.3.2.a, 5.4.2.2); a bound of a mode declaration is elaborated in an environ around that of
the declaration (RR 4.6.2.a). A name that a local generator makes there is local to that environ:
the routine may use it, and it is gone when the call has ended.

```
PROC note = (REF INT x) VOID: SKIP;
REF INT keep;
note (keep := LOC INT := 1);                # failure: scope (the assignation) #
REF INT r = (LOC INT := 0) +:= 1;           # failure: scope (the formula yields the name) #
INT v = (LOC INT := 0) +:= 1                # failure: scope, although only the value is wanted #
```

The requirement is on the yield itself, so the third line fails like the second: the name would
be dereferenced behind the formula. The same holds for a routine that yields a name of its own
locals, or a routine made over them, wherever the caller uses the yield at once. Only a yield
that is voided is not checked. The Report leaves these situations undefined; implementations
that take such a generator for local to the range around run the lines above (GNU Algol 68 and
Algol 68 Genie do, and three programs of GNU's test suite expect it), while the MC ALGOL 68 Test
Set calls the formula a scope error. PA/68 keeps the letter.

**The scope of a routine made inside the body of a future (decision D69).** The body of a future
holds what it applies from outside as values of its own, taken when the future is created
(Foundation §5.3.1, §5.3.2b). A routine text inside the body that applies one of them needs the
environ of the body, where the value lies, and so is newer than the future: it cannot be the
future's result (Foundation §2.13.8).

```
INT base := 10;
FUT PURE PROC (INT) INT f = ASYNC BEGIN PURE PROC add = (INT i) INT: i + base; add END;
PURE PROC (INT) INT g = AWAIT f                         # failure: scope #
```

This holds wherever `base` is declared: in a range of the program, in the outermost range of a
module (whose declarations are primal for everything else), in an earlier input of a session; and
for a constant or a routine as for a variable. Only the declarations of the standard environment
are not held by a body: a routine made inside a body that applies nothing else is primal and may
be its result. A routine over the body's values may be called inside the body, whose result is
then the value worked out.

---

## 8. Memory model (Foundation §4.4)

8.1 Inseparability width W = 64 bits. Together with §2.5 this makes every elementary
assignment and dereferencing inseparable.

8.2 Default mode: SC-IA (Foundation §4.4.3) for both profiles. Accesses to potentially
shared locations compile to sequentially consistent atomic operations (Foundation §4.4.4).

8.3 Relaxed mode (Foundation §4.4.5, optional) is not provided. `--memory-model=relaxed` is an unknown switch, and
`PR memory model relaxed PR` is passed over with the warning `W-pragmat`.

8.4 The environment of a pure routine (Foundation §6.2.2, §6.2.4). A pure routine text whose
routine is never held as a value (it is declared, only ever called, captured by no
deterministic body and applied by no pure text that is itself held) needs no record: the
routine exists for the length of its calls, where what it applies is as it was at its
elaboration. The elaboration of any other pure
routine text copies into a record of the heap every value the text applies from outside that
could end or change while the routine value exists: what is declared in a routine, a body, a
loop, a choice or any range that can be elaborated more than once, and what a deterministic
body around the text holds. Rows and structures are copied as values are (their storage is
immutable and shared). What is declared in a range that is elaborated exactly once (the
outermost range of a module or of the particular program, and a closed clause standing
directly in such a range with no label before it) is not copied: such a declaration is never
ascribed again, its readiness is established statically (`E-PURE-2`), and the routine reads
it where it is. The pure routine texts of one defining list that apply one another share the
layout of one record; each member's value has a record of its own with the same contents.
The record also keeps the ages of the environs that routines made inside the text need for
their own scopes. It is unreachable for the program and is released by the collector. The scope of the
routine value is that of its necessary environ, as for any routine text: the record gives no
permission that scope does not give, and a future that holds the routine has that scope.
A jump in a position that requires a pure routine is rejected (`E-CAP-3`): the routine it
would make leaves itself.

---

## 9. Floating-point policy (Foundation §5.12.3)

| Item | Choice |
|---|---|
| formats | §2.3: FP4 E2M1, FP8 E4M3, binary32, binary64, x87 extended (decision D29) |
| rounding | round to nearest, ties to even; no runtime rounding-mode changes |
| rewrites | none that change values: no fused multiply-add contraction, no reassociation, no excess precision, subnormals preserved |
| `sqrt` | correctly rounded for every format |
| other RR 10.2.3.12 functions | one documented implementation per function and format, identical bits in every execution mode: PA/68's own text in the runtime core (`rt/core`, `doc/floating.md`) |
| conversions | correctly rounded: widening, `ENTIER`, `ROUND`, denotations, `whole`, `fixed`, `float` |
| operators with an integral operand | Foundation §9.1. At `SHORT`, the plain size, `LONG` and `LONG LONG` the integer is widened to the real format of its size first, as the Report writes it, and enters the operation with no more precision. At `SHORT SHORT` and `SHORT SHORT SHORT` it is taken at its exact value (§2.3; S10 of §6; the two rows of §7) |
| exceptions | default `trap` (failure class `real exception`); `PR real exceptions ieee PR` selects `ieee` for the program, as `--check=no-real` does |
| NaNs | under `ieee` (the check `real` off) a NaN's sign and payload, which a program sees through foreign code, are the same on every engine (decided by the owner, 2026-12-13). An operation of binary64 or binary32 (`+`, `-`, `*`, `/`, their assigning forms and their forms with an integral operand, `**`) whose operands include a NaN yields the left NaN operand quieted (sign and payload kept, the quiet bit set), else the right one; an invalid operation with no NaN operand (`0 / 0`, an infinity less an infinity, `0 * ` an infinity, `sqrt` and `ln` of a negative number) yields the processor's default NaN: the sign set, quiet, no payload (`fff8000000000000`, `ffc00000`). `SHORT REAL ** INT` is computed in binary64 and rounded once, on every engine. The operations of the x87 format (`LONG REAL` and `LONG LONG REAL`: `+`, `-`, `*`, `/`, their assigning forms and their forms with an integral operand, and `**` with an integral exponent, a product by product) have the processor's rule: of two NaNs the one with the larger significand, of equal significands the positive one, a quiet one before a signalling one; one NaN quieted; the default NaN `ffff c000000000000000`. Monadic `-`, `ABS` and `+` change the sign bit alone (a signalling NaN stays one); `LENG` and `SHORTEN` keep the sign and the payload's leading bits, quieted, and a conversion between two sizes of one format (`LONG REAL` and `LONG LONG REAL`, both the x87 format) changes nothing of the value, a signalling NaN included; a function of RR 10.2.3.12, `**` of two reals and `ARG` of a NaN yield that NaN quieted (of two NaN arguments the left one, the real part before the imaginary one, at every size: the x87 rule is the rule of the operations alone; IEEE 754's `pow` has `1 ** x` and `x ** 0` 1 for a NaN x too). FP8 holds one NaN of each sign; FP4, which has none, holds a NaN result as FP8 does. The parts of a complex result follow one formula on every engine, every step a real operation by these rules. Without the real check (`ieee`) a part is whatever the formula gives, a division by a zero norm included (`(1 I 0) / (0 I 0)` is two default NaNs). Under the check (`trap`) a divisor's or a negative power's zero norm is a division by zero, and a complex result (of `+`, `-`, `*`, `/`, `**`, their assigning forms, the monadic `-`, `+` and `CONJ`; `ABS`, `ARG`, `RE` and `IM` are real results) with a part that is not finite fails as a real result does, the real part first (a NaN "invalid real operation", an infinity "real overflow", a part of a `SHORT COMPL`, `SHORT SHORT COMPL` or `SHORT SHORT SHORT COMPL` beyond its format after its rounding "real overflow in a short real"); an assigning form leaves the name as it was; the formula's steps are not checked one by one, so `(1 I 0) / (1e200 I 1e200)` is (0, -0) (the coordinator's decision of 2026-12-14, X221: manifest §7's rule, the way `REAL ** INT` is checked). The formula: `a * b` is (re a × re b − im a × im b, re a × im b + im a × re b); `a / b` divides (re a × re b + im a × im b, im a × re b − re a × im b) by re b × re b + im b × im b (RR 10.2.3.7.m's formula has the same values for numbers and other NaNs); `ABS a` is the square root of re a × re a + im a × im a; `a ** n` is \|n\| products from 1, divided by the norm for a negative n; `COMPL` and the three `SHORT` sizes compute in binary64, a part of a `SHORT COMPL`, `SHORT SHORT COMPL` and `SHORT SHORT SHORT COMPL` rounded once to binary32, FP8 and FP4 (X228), `LONG COMPL` in the x87 format; `I` and `+*` of two integers widen each to the real of the size. What the reference engine cannot hold: §12 |
| reductions in extension libraries | fixed association trees depending only on bounds (Foundation §5.12.3 item 7) |

---

## 10. Resource limits (Foundation §8.7)

These are the limits as they are.

| Resource | Limit | Exhaustion behaviour |
|---|---|---|
| stack of the user task | operating-system limit (8 MiB default on Linux); or the size the program asks for, `PR main stack SIZE PR` or `PA68_MAIN_STACK` (X210, D117): a stack of its own, the guard of 1 MiB below it not counted | failure, class `resource exhaustion` |
| stack of a `PAR` constituent, and of a worker that runs deterministic children and futures | 256 MiB, taken as it is used, with a guard of 1 MiB below it; or the size the program asks for, `PR task stack SIZE PR` or `PA68_TASK_STACK` (X210) | failure, class `resource exhaustion` |
| depth of the calls in the reference interpreter (whose activations lie on the heap), counted along the chain of calls and creations (a task starts at its creator's depth) | 100 000, `PA68_CALL_DEPTH`; raised, never lowered, to a call per 48 bytes of the main stack in force (`PA68_MAIN_STACK` where it is set, else the largest the program's units ask for; X210, D117's second addendum); a recursion with large activations takes more memory before it (85 KB a call at stage 1 with a local row of a thousand integers) | failure, class `resource exhaustion` (X188) |
| heap | available virtual memory | failure, class `resource exhaustion` |
| simultaneously existing logical tasks | none of its own: the memory | failure, class `resource exhaustion` |
| worker threads | 1 to number of processors, default number of processors | option, not a failure |
| open files and channels | operating-system limit | transput event, not a failure |
| row dimensions | none of its own | |
| the elements of a dimension of a row | `max int`; the bounds are any integers, and a dimension whose upper bound is less than its lower one has none | failure, class `implementation` |
| a bound that a trim yields | an integer: `d + (u - l)`, worked out exactly | failure, class `implementation` |
| the elements of one row | less than 2^47 bytes (the user address space of x86-64 Linux) | failure, class `resource exhaustion` |
| nesting depth of the source (brackets, clauses) | 1024 | static error (`E-SYN-1`) |

As built (2026-11-12): a program compiled natively or through C, and one run by the interactive engine, ends an
exhausted stack and memory the system refuses (to the program or to the runtime's own tables) with the failure
`resource exhaustion` and status 71; for the stack the position is not reported, and what the program had written
to its standard output is written first. The reference interpreter ends a recursion deeper than its depth of calls
with the same failure and line, at both stages (since 2026-12-05; before, an endless recursion ran until the memory
was refused), the line chosen as the native engine at one worker chooses it (a task made inside a constituent of a
`PAR`, at any depth, has the constituent's line); memory the system refuses to the one built by the bootstrap
compiler ends it with that compiler's runtime's abort.

As built (2026-12-11, X203a): the end of a stack is a fault in the guard of the stack in use, the main thread's (the
end its limit gives it, or the gap of the system above a mapping that lies closer), a worker's or a constituent's; a
fault anywhere else is the system's, also one just above a stack. Where the main thread's stack has no limit the
test of before stays (a fault near the stack pointer). The native code touches a frame, a task's frame or stack
arguments of more than 64 KiB page by page from the top down, so no frame steps over a guard of 1 MiB.

As built (2026-12-11, X203b, D115): in a task the end of a stack is that task's failure (Foundation 5.11.1) where the
runtime can unwind the task safely; selected (5.11.2), propagated by `AWAIT` and dropped where nobody observes the
task (5.10, D114), as any failure; in a session an input whose stack ends fails and the session goes on. The user
task of a program and a constituent of a `PAR` stay program failures (8.8). Where the runtime can unwind it differs
by engine (8.7, "where practicable"):

- The reference interpreter, at both stages: always; its end is its depth of calls (100 000 by default,
  `PA68_CALL_DEPTH`), the same in every task.
- The compiled engines (natively, through C, the interactive engine, the compiled session): where the end comes in
  the program's compiled code, the pool's lock not held, no group begun and not joined; and at a poll, an `AWAIT`,
  the begin of a group or a parallel loop entered with less than 16 KiB left (the runtime keeps that much for what
  it does below such an entry). Natively every routine that is not bare reads its stack 16 KiB below its frame at
  its entry, so a helper of the runtime it calls meets no end first; through C there is no such probe. The program
  ends where the end comes inside the runtime or a foreign function beyond that, with the pool's lock held, with a
  group begun and not joined, or on a helper thread. Of the review's shapes (four workers, ten runs an engine): a
  future nobody awaits whose levels make a row, join a string, call `sin` through C, or begin a `DPAR`: dropped, the
  program goes on, on every engine; an awaited unit of a `DPAR` with a row a level: the unit's failure on every
  engine; a compiled session whose input's recursion makes a row a level: the input fails and the session goes on
  (twenty of twenty).

As built (2026-12-13, X210, D117 and its two addenda): a program says the stacks it needs with `PR main stack SIZE
PR` (the user task) and `PR task stack SIZE PR` (a worker's and a constituent's), SIZE digits with K, M, G or T from
64K to 1T (`doc/options.md`). Every unit may say so, a module given, found, of the library or compiled apart (in its
interface) as much as the program: each stack is the largest any unit asks for, and where the program asks for less
than a module, the larger is taken with `W-stack`. `PA68_MAIN_STACK` and `PA68_TASK_STACK` override the result when the
program starts, exactly (a value that is no size ends it with status 2). The user task then runs on a stack of its own
in the main thread, whatever the shell's limit; a worker's and a constituent's stacks have the size asked for. The
reference interpreter raises its depth of calls to a call per 48 bytes of the main stack in force, the variable's
where it is set as on the compiled engines (the least a compiled engine takes for a level: the smallest recursion
through C), where that is larger than its depth, and nothing lowers it during the run; a constituent of a `PAR` there still counts its calls along the chain. A session's stacks are fixed when it
starts (the standard environment, the modules given with `--prelude` and what is found for them, the variables); a
stack pragmat of an input is passed over with `W-stack`. One difference stays: a session of the interactive engine that
PA/68 compiled (`pa68i` of stage 1) may have made workers for its own compilation, with more than one worker, before a
program it runs asks for its task stack, and those keep the stack they were made with.

So the outcome of a program whose task exhausts its stack can differ between the reference interpreter and the
compiled engines, and between the compiled engines, where the end comes inside the runtime on one and in compiled
code on the other; where both make it the task's failure, the line is the same: the task path is written whole up to
2000 characters and longer as its first 2000 characters and `...` on every engine, so a recursion through `DPAR`
clauses names the same path wherever its stack ended (`tests/stackend/nested_end.a68`). The count of a note does not
agree: an `AWAIT` that an outcome passes again in a row is one note with its count, `(N times)`, and through futures
the count is the depth at which the stack ended. The notes are counted for every outcome, so the standard error of
programs that never exhaust a stack changes too: a failure at the bottom of a recursion through 40 futures had 39
notes, one a line, and has one line, `... propagated through AWAIT (39 times)`. And a failure that comes up a deep
recursion through `DPAR` clauses or awaited futures at several workers, as the end of its stack now does, can take
minutes on the compiled engines (the pool walks the chain at every level: ROADMAP).

The failure of a `DPAR` or a `DPAR FOR` is selected by Foundation 5.11.2 as always: the lowest-numbered unit that
fails, once the units before it have terminated. Whether a unit's stack ends, and so whether it fails at all, depends
on the stack that runs it: its creator's (what is left of it; the user task's is the system's limit, 8 GiB under the
tools) or a worker's (256 MiB). So in `DPAR (depth (1500000), a[9])` the first unit fails or not by the stack it ran
on: through C at one worker it fails and its `F-resource-exhaustion` is selected, at 128 workers it does not and the
second unit's `F-bounds` is; the interactive engine has it the other way round (the second Beta 1 review's F5).
Resource exhaustion is outside the determinism promise (Foundation 8.7, 5.13). Since X210 the sizes are the program's
to set (`PR main stack SIZE PR`, `PR task stack SIZE PR`, below): with both stacks of one size every compiled engine
gives such a unit the same stack whatever ran it, but for what its creator has used of its own where it runs the unit
in place, and a program that asks for enough meets no end, and its outcome is the Report's on every engine.

As built (2026-11-18). The bounds of a row are any integers, as the Report has them (RR 2.1.3.4.b, c): a dimension
whose upper bound is less than its lower one has no elements, however far apart the two lie, and the row is made
and used as any row without elements (`[max int : - max int]`; the difference of such bounds is no integer, and no
engine, no text of the prelude and none of the library forms a number of elements from it without comparing
first). A dimension that has elements has an integral number of them: a generator with a dimension from `l` to `u`,
`u - l` above `max int - 1`, is the failure `implementation` (`a bound, or the number of elements of a dimension,
beyond the integers`), whatever its other dimensions are. The bounds of a trim are `d` and `d + (u - l)` (RR
5.3.2.2.a), worked out exactly: the trim is that failure where its upper bound is no integer, and is made wherever
it is one, also where the difference `u - l` of a trim without elements is none. A program's own arithmetic on
bounds is integral arithmetic (`UPB a - LWB a + 1` of such a row wraps; `--check=overflow` reports it; `ELEMS a` is
the number of elements). A row whose elements would take 2^47 bytes or more is the failure `resource exhaustion`
(`a row beyond the address space`), and so are the row a `DPAR FOR` would yield, a text `n` times and a number
laid out in a width of so many characters. Each is refused where it is made, before any storage is taken, with its
position, on every engine; the dimensions are asked first. A row below that limit which the data stack or the
system's memory does not hold is the exhaustion of the paragraph above. The reference interpreter built by the
bootstrap compiler keeps bounds and numbers of elements in the 32 bits of its host: for what those do not hold it
fails with `implementation`.

---

## 11. Dependencies

| Dependency | Role | Status |
|---|---|---|
| Linux on x86-64 | first and only supported target: x86-64-v4 (AVX-512 F, BW, CD, DQ, VL) by default and in every release package, x86-64-v3 or the x86-64 baseline in a build bootstrapped for it (`PA68_MARCH`, D105) | fixed |
| C compiler (GCC) and the C runtime library | the bootstrap stage, programs compiled through C, assembling and linking native programs; `libc` for system calls through the foreign interface | permanent |
| Rust toolchain, stable, `extern "C"` only | hardware-level runtime layer (threads, synchronization, stacks, memory, signals) and the collector core | permanent (decision D2) |
| GNU Algol 68 (GCC ≥ 17) | compiles stage 0 only | bootstrap only |
| Algol 68 Genie | test oracle for transput, formats and `PAR` | development only, never a runtime dependency |
| external devices | standard input, output and error as text channels; files by path; no other devices | fixed |
| the drivers' libraries of attached devices (`libcuda.so.1`, `libOpenCL.so.1` and the vendors' installable client drivers; companion V, `spec/vec.md` §8) | loaded at run time where a list of devices names them (`--vec`, `PA68_VEC`), never linked | from 0.5.0 |

A compiled program depends at run time only on `libc` (with `libm`) and the PA/68 runtime.

---

## 12. Implementation status (stage 1, 2026-11-07)

Milestone D (Foundation §11.4) was reached on 2026-11-07: every diagnostic code of §10.3.1 but `E-LEX-1`
(retired by Amendment 6) has its positive and negative test, the purity
classification is `doc/purity.md`, the floating-point policy is implemented and `make check-fp` shows the
reference, C and native engines agreeing bit for bit, and the first extension libraries are `rt/lib`
(`doc/libraries.md`).

The compiler built by itself through the C backend (`doc/bootstrap.md`, `doc/cabi.md`) and the
reference engine implement this manifest with these documented deviations, all recorded as
decision D18 and to be removed by the numeric ladder work (plan WP N) and the native runtime
(Milestone C):

| Item | Specified | Stage 1 |
|---|---|---|
| §2.1 integral sizes | 8/16/32/64/128/128 (D29) | as specified (`tests/run/sizes.a68`, `wide.a68`): the reference engine keeps the 128-bit values in a software word of 16-bit limbs (`src/engine/widenum.a68`), the C backend in `__int128` |
| §2.2 bits, bytes | 8/16/32/64/128/128; bytes of 8..128 characters | as specified; `L BYTES` is the Report's structure in every engine (D54; `tests/run/bytes.a68`, `tests/transput/bytes.a68`, `tests/modes/bytes.a68`) |
| §2.3 reals | FP4, FP8, binary32, binary64, FP80, FP80 | as specified in compiled code (`long double`); the stage-0 reference engine, compiled by ga68, computes the `LONG` reals in its host's binary64 and is not the reference for them (the stage-1 engine is); every size's conversions to text run in that size (`tests/run/longreal.a68`); the reference engine built for WebAssembly (the browser's, D128) refuses them at the program's first `LONG` real (section 2.3, `tests/web/fail_long_real.a68`) |
| §2.4 enquiries | derived | as specified; the stage-0 reference engine reports its host's `long max real` and `long small real` |
| §4 representation | D24, D25 | implemented: mixed-case bold words, `{ }`, Markdown units (`tests/lex/conventions.a68`, `literate.a68.md`) |
| RR 4.6.2.c, a bound that applies its own mode again | elaborated where the mode is applied; the recursion is the run's | a mode whose bound applies the mode again through its generators is a routine of its own (X188) whatever branch is taken (whether a branch is taken is not decidable; a plain bound lowered in place gave such a mode no bounds, without a word): refused inside an `ASYNC` clause or a pure text that applies it from outside (`E-EFF-100`) and in a module compiled for linking (`E-MOD-21`), and applied before its declaration is elaborated it fails (D80), also where the branch is never taken (`tests/run/fail_bound_untaken_*.a68`); making routine bounds at the beginning of their range would lift the last |
| §3.1 `REPR` out of range | failure `undefined value` | checked on every engine: a negative integer, a surrogate code, an integer above `max abs char` (`tests/run/fail_repr*.a68`, `repr_range.a68`) |
| §3.3 encodings | UTF-8 | as specified; standard input is line-buffered; binary transput stores the Report's book characters in each value's own size (`doc/transput.md`), a `BYTES` value as the characters of its row |
| RR 10.3.2.2.c, 10.3.3.2.a a real that is read | `string to l real`: the digits scaled by a power of ten | the correctly rounded value of the format read into (2, 4, 24, 53 and 64 significand bits, by the size), rounded once, without a format and under one, a part of a complex number as a real alone; beyond the largest value: a value error, and the name keeps its value. The first-stage reference engine reads `LONG REAL` in binary64 (`doc/transput.md`) |
| RR 10.3.5.1.a, 10.3.5.2.a a bits value under a bits pattern | through the integer of the size, which has no value for bits whose first bit is set | every value of the size is written and read, digits that denote more bits than the size has are a value error (`doc/transput/values.md`, "Bits values") |
| RR 10.3.6 binary transput of a text that was read in | the characters of a book; how a text outside becomes one is left open | the characters 10 and 12 end lines and pages of the book, and are characters for binary input and output (`doc/transput/values.md`, "Bytes that end a line or a page") |
| RR 10.3.2.1.g, 10.3.5.1.a a real written under a picture | `standardize` scales the number by powers of ten in its own arithmetic; `subfixed` adds half a unit in binary | the digits of the exact value, rounded once, a tie away from zero (D26), with an exponent frame and without; an infinity or a value that is no number: a value error (`doc/transput/values.md`, "The digits of pictures") |
| RR 10.3.1.3 an event routine that yields true | asked again while the condition holds (for ever where nothing changes); at a format's end without another format, and for a character on input that is not expected, `undefined` | asked again where it changed the state of the file and the condition holds; `F-event-not-mended` where it changed nothing; at a format's end, where the condition is not asked again, `F-event-not-mended` where it gave the file no other format, whatever else it changed; on input `F-transput` for a suggestion that is not expected (Foundation 3.8, D118; `doc/transput/events.md`, "An event routine that changes nothing"); no count of calls; a format that begins again and comes to its end for the same value with nothing of the file changed fails too, where the Report calls the routine at every end (RR 10.3.5.b) |
| RR 10.3.5.b, 10.3.4.1.1.dd, gg a collection repeated no times | by the remarks a collection is repeated n times, and a negative n is treated as 0; by the letter of `get next picture`, which looks at the count behind the last picture alone, its pictures are selected once | as the remarks say: it is passed over, its pictures take no value, and its two insertions are performed (`tests/transput/format_no_times.a68`; `doc/transput/formats.md`, "Collections of no times") |
| RR 10.3.1.4.b, cc the sizes `establish` gives | `p` pages of `l` lines of `c` characters | as specified for a stream on the stand out channel and a named book on the stand back channel (D111): a page ends behind its line `l`, writing behind page `p` calls `on physical file end` (default: `F-transput`, "the book has no page left (the physical file end)"); a size not above 0 is no bound, an extension of PA/68's; `create`, `open` and `associate` with a string have no bound; a named book opened again in the same run has the bounds `establish` gave it, one established in another run has none (the host file keeps the text, not the bounds: a difference from the Report's book; `doc/transput.md`) |
| RR 10.3.1.4 a file on the stand back channel | the Report's book, kept when the file is closed | a book in memory that lies in the file its identification names: read at `open`, written at `close` and `lock`; also written where the particular program ends with the file open (not when it fails, nor at the end of a session); `scratch` writes nothing (`doc/transput/files.md`, "Books on the stand back channel") |
| RR 10.3.1.6 `backspace`, `set char number` | the Report's book | in every kind of book; on an output stream the position steps back in the line that is being written and not behind what has been written out, and `space` before the logical end steps forward in it and writes nothing (X241): when the same file is read through any descriptor, before the standard input is read or anything goes to the standard error, at `close` and `flush` (`F-transput`, also for what is put in the place of characters that are out; a character 10 or 12 put before the end of the line takes the place of a character; `doc/transput/streams.md`, "The line of an output stream") |
| §7 undefined value | all-zero bits inside deterministic bodies | every storage starts as the zero pattern of its mode (D16: `CHAR` blank, rows `[1 : 0]`), everywhere |
| §7 real exceptions | `trap` | as specified (D37, `doc/floating.md`): every real result is tested in all three engines; `--check=no-real` or `PR real exceptions ieee PR` selects `ieee` |
| §7 integral overflow | wrap-around; failure under the `overflow` check (D27) | as specified: the reference engine checks by default, `pa68c` wraps unless `--check=overflow` |
| §7 `ROUND`, `ABS` of bits | D26, D27 | as specified on every engine (`tests/run/round.a68`, `wrap.a68`); `ENTIER` and `ROUND` beyond the integers, of an infinity or a NaN, as section 7 says (X187: `tests/run/round_ends.a68`, `fail_round_beyond.a68` and the other failures, `tests/fp/round_extended.a68`) |
| §9 NaNs | the same sign and payload on every engine | as specified on the compiled engines and in the reference engine's operations (`tests/run/nan_rule.a68`, `compl_rule.a68`, `compl_short.a68`, `compl_nan_ieee.a68`, `compl_ieee.a68`, `compl_nan_equal.a68`, `tests/fp/long_nan.a68`, `compl_long_ieee.a68`, `nan_signalling.a68`, `compl_signalling.a68`; `I` and `+*` of two reals are the display `(a, b)`, RR 10.2.3.4.s, whose parts are the operands: a signalling NaN stays one, X230c). The reference engine holds every real in its widest format: it quiets a signalling NaN as it takes it from C (the stage-0 engine a `SHORT REAL` one, the stage-1 engine every one), so a signalling NaN that is only held stays one on the compiled engines alone; the stage-1 engine takes a `LONG REAL` NaN from C through a double, which loses the eleven lowest bits of its payload; the stage-0 engine has no x87 format (above) |
| §9 conversions | correctly rounded | as specified (D38, `doc/floating.md`): exact decimal expansions and correctly rounded denotations through `BIGNUM`; the stage-0 reference engine converts `LONG` denotations in binary64 |
| Foundation §9.1, operators with an integral operand | the Report’s text at `SHORT`, the plain size and `LONG`; the exact integer at `SHORT SHORT` and `SHORT SHORT SHORT` | as specified, on every engine: at `SHORT SHORT` and `SHORT SHORT SHORT` the integer at its exact value; at `SHORT` (X232), the plain size and `LONG` the integer rounded to the format of its size first (a `SHORT INT` to binary32 before it is taken into binary64), so `SHORT 1.0 + SHORT 16777217` is 16777216 and `SHORT 16777216.0 = SHORT 16777217` is `TRUE` |
| §9 `sqrt`, functions | correctly rounded, no folding | as specified: `sqrt` by the processor or the C library, which IEEE 754 has round correctly; the others PA/68's own text, one implementation per format on every engine but the reference interpreter of the first stage, which takes the C library's (`doc/floating.md`); the C path compiled with `-ffp-contract=off` |
| §10 limits | as in §10 | the data stack of a program is 1 GiB (`doc/cabi/storage.md`) |
| §7.1, §7.5 optimisation | semantics-preserving transformations only, selected explicitly | the IR optimiser `OPT` (`--opt`, `doc/ir.md`; Milestone E in progress, `plan/x_design.md`): the same IR for all three engines, verified after the pass, checked by the three-engine differential with the `--opt` variant and the native fixpoint; the native backend's own rewrites change no semantics by construction |
| Foundation §2.13.5.1 reference-distinguished operator families | rejected with `E-PURE-4` | no check of its own and no such diagnostic (decision D66). The section lets the Report's independence and identification apply first, and they leave it nothing to find: two operators of one symbol whose operand tuples differ by reference layers alone are firmly related (a name is firmly coerced to its value), so in one range the pair is refused (`E-ID-7`, RR 7.1.1) and of two ranges the inner declaration hides the outer one (RR 7.2.1.a), which then is not a declaration the application could identify. The text of the Foundation stands as it is; the check was removed when operators came to be hidden as the Report has it (`tests/effects/rejected.a68`, `tests/run/fail_hidden_operator.a68`) |
| RR 4.7.1, 4.6.1.b deflexing | a value has no flexible row inside it, at any depth; a formal declarer specifies a deflexed mode | as specified since X128 for values, for the parameters of operators and for the constituents of unions, and since X225 in the mode table itself: a formal declarer specifies the deflexed mode wherever it stands, in a routine mode, `PURE` or not, after `FUT`, in a union, and by itself (`PROC (STRING) INT` is `PROC ([] CHAR) INT`, `FUT STRING` is `FUT [] CHAR`; Foundation 1.3.1 Amendment 4, §2.13.1; `tests/run/formal_deflex.a68`). What the Report says changes what some programs meant before: operators on `[] STRING`, on `[] [] CHAR` and on `REF FLEX [] STRING`, or on a structure with a flexible field and on the structure without it, are firmly related (RR 7.1.1.n), so two of them in one range are `E-ID-7`, two revealed by the modules of one revelation `E-MOD-3`, and one declared in an inner range hides the others outside, also one that a module reveals (RR 7.2.1.a); a union of such modes is of one mode (`E-MODE-103`, RR 4.6.1.s), and a name or a parameterless routine of one beside another is incestuous (`E-MODE-138`, RR 4.7.1.f), `UNION (REF FLEX [] INT, [] INT)` too. Algol 68 Genie agrees where it deflexes (rows of rows; it deflexes no structures): `tests/run/deflex_hide.a68`, `deflex_unions.a68`, `fail_deflex_related.a68`, `fail_deflex_modules.a68`, `fail_deflex_unions.a68` |
| RR 3.2.1.b a semicolon before the closing symbol of a clause | not produced by the syntax | accepted, told as `W-separator` and taken as if it were not there (decision D65), also behind the last unit of a program written without `BEGIN` and `END`: Algol 68 Genie and GNU Algol 68 take it silently, and valid programs of both their test suites have it (`tests/run/separator.a68`). A comma, a label or `EXIT` with no unit behind it, a unit behind `EXIT` with no label, a declaration in front of `EXIT`, and an empty clause, are errors |
| RR 4.4.1.b, d, f, 4.5.1.b, c the source of a declaration without a declarer (`PROC f = ...`, `PROC f := ...`, `OP x = ...` without a plan) | a routine text | a routine text; for an identity declaration any unit of a routine mode as well, a second name of a routine (`PROC h = fs[1]`, `PROC q = (c \| f \| g)`) of the mode of its source: an extension of PA/68's in both profiles, which its own texts use. A source of no routine mode, and a source of a procedure variable or an operation that is a routine but no routine text, are `E-MODE-147` (they declared a value of another mode or ended in an internal fault: X211); `PURE` before a source that is no routine text qualifies nothing, so that source has a `PURE PROC` mode or it is `E-MODE-3` (`tests/run/proc_source.a68`, `tests/run/fail_proc_source.a68`) |

Everything else in §§1, 3.4, 4, 5, 6 and 7 is implemented as written and exercised by the
corpora (`make check`), but for the limits of single engines that
`spec/conformance.md` lists in its section 11. The conformance statement says, construct by construct, what of the Foundation, the
Report and the companions is implemented.
