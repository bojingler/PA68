# PA/68 Baseline Manifest

**Manifest version:** 0.1 (draft). **Status:** companion to Foundation Specification Release 1.3.1, §0.2.

This document records every choice that the Revised Report leaves to the implementation and
that the Foundation requires PA/68 to fix: the baseline text, lengths and precisions, the
character set, the hardware representation, the profiles, the selected alternatives, the
policies for Report-undefined situations, the memory model, the floating-point policy,
resource limits and external dependencies. Items marked **(provisional)** have not yet been
exercised by an implementation and may change without a version increment until the first
release; every other item is part of the compatibility contract.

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

## 2. Lengths and precisions (Foundation §0.2; decision D4)

### 2.1 Integral modes

| Mode | Representation | `L max int` |
|---|---|---|
| `SHORT SHORT INT` | 16-bit two's complement | 32767 |
| `SHORT INT` | 32-bit two's complement | 2147483647 |
| `INT` | 64-bit two's complement | 9223372036854775807 |
| `LONG INT` | 128-bit two's complement | 170141183460469231731687303715884105727 |
| `LONG LONG INT` | arbitrary-precision software integer, sign and magnitude, magnitude bounded by `long long int digits` decimal digits **(provisional)** | 10^`long long int digits` − 1 |

`int lengths` = 3 (`INT`, `LONG INT`, `LONG LONG INT`); `int shorths` = 3 (`INT`, `SHORT
INT`, `SHORT SHORT INT`). Lengths beyond `LONG LONG` and shorths beyond `SHORT SHORT` are
the same modes as `LONG LONG INT` and `SHORT SHORT INT` respectively (RR 10.2.1).

`long long int digits` is a compilation parameter, default 256, selectable per compilation
unit by `PR long long digits n PR` with n ≥ 39 so that every `LONG INT` value widens
exactly **(provisional)**. Arithmetic on `LONG LONG INT` is exact up to the bound; exceeding
it is a failure of class `integral overflow` like any other integral overflow (§7). The
bound exists only so that `long long max int` denotes a value, as RR 10.2.1 requires.

The minimum value of each two's complement mode is −`L max int` − 1; its use is permitted.

### 2.2 Bits and bytes

| Mode | `L bits width` | Representation |
|---|---|---|
| `SHORT SHORT BITS` | 16 | unsigned 16-bit word |
| `SHORT BITS` | 32 | unsigned 32-bit word |
| `BITS` | 64 | unsigned 64-bit word |
| `LONG BITS` | 128 | two 64-bit words |
| `LONG LONG BITS` | 256 **(provisional)** | four 64-bit words |

`bits lengths` = 3, `bits shorths` = 3. `LONG LONG BITS` has a fixed width because
`long long bits width` must denote a value and `BIN` of a `LONG LONG INT` must have a
defined width; 256 is the smallest multiple of 64 that exceeds `LONG BITS` and holds the
common 256-bit digests and vector lanes. `BIN` applied to an integral value whose two's
complement representation does not fit the corresponding bits width is Report-undefined;
PA/68 yields the low-order bits (the Report profile does not promise this; see §7).

| Mode | `L bytes width` (characters) |
|---|---|
| `SHORT SHORT BYTES` | 8 **(provisional)** |
| `SHORT BYTES` | 16 **(provisional)** |
| `BYTES` | 32 |
| `LONG BYTES` | 64 **(provisional)** |
| `LONG LONG BYTES` | 128 **(provisional)** |

`bytes lengths` = 3, `bytes shorths` = 3. A byte in the sense of RR 10.2.2 is one `CHAR`
(§3); a `BYTES` value therefore occupies 32 × 4 bytes of storage.

### 2.3 Real modes

| Mode | Format | `L max real` | `L small real` |
|---|---|---|---|
| `SHORT REAL` | IEEE 754 binary32 | 3.4028234663852886e38 | 1.1920928955078125e−7 (2^−23) |
| `REAL` | IEEE 754 binary64 | 1.7976931348623157e308 | 2.220446049250313e−16 (2^−52) |
| `LONG REAL` | IEEE 754 binary128, software until native | 1.189731495357231765085759326628007e4932 | 1.925929944387235853055977942584927e−34 (2^−112) |
| `LONG LONG REAL` | software binary floating point, significand `long long real bits`, 32-bit exponent, round to nearest even **(provisional)** | (2 − 2^(1−S)) × 2^(2^31 − 1) with S = significand bits | 2^(1−S) |

`real lengths` = 3 (`REAL`, `LONG REAL`, `LONG LONG REAL`); `real shorths` = 2 (`REAL`,
`SHORT REAL`); `SHORT SHORT REAL` is the same mode as `SHORT REAL`.

`long long real bits` derives from the compilation parameter `long long real digits`
(default 64, selectable by `PR long long digits n PR`, the same pragmat as for integers): it
is the smallest multiple of 64 bits such that the significand carries at least n + 1
decimal digits, i.e. S = 64 × ⌈(n + 1) × log₂10 / 64⌉; for n = 64, S = 256 **(provisional)**.
`L small real` is the smallest `L REAL` x such that 1 + x ≠ 1 (RR 10.2.1), which for a
binary format with S significand bits is 2^(1−S).

### 2.4 Environment enquiries derived from this section

`L max int`, `L max real`, `L small real`, `L bits width`, `L bytes width` have the values of
the tables above for every length. `L int width`, `L real width`, `L exp width` are the
decimal widths implied by them (RR 10.2.1): `int width` = 19, `long int width` = 39,
`long long int width` = `long long int digits`; `real width` = 15, `exp width` = 3;
`long real width` = 33, `long exp width` = 4; `long long real width` = `long long real
digits`, `long long exp width` = 10 **(provisional)**.

### 2.5 Inseparability of wide values (Foundation §4.4.2)

Every elementary value whose representation exceeds the inseparability width W = 64 (§8)
(`LONG INT`, `LONG LONG INT`, `LONG BITS`, `LONG LONG BITS`, `LONG REAL`, `LONG LONG REAL`,
all `BYTES` variants) is stored in a name as a single pointer to an immutable record, so
that assignment to and dereferencing of such a name are inseparable actions. I1 of
Foundation §4.4.2 therefore holds for every size, and no torn wide value is observable.
Records are shared freely because they are never mutated; copying a value copies the
pointer.

---

## 3. Characters (decision D5)

3.1 `CHAR` is a Unicode scalar value (code points 0 to 1114111 excluding the surrogate
range 55296 to 57343), stored as a 32-bit unit (UCS-4). `max abs char` = 1114111. `ABS` and
`REPR` are the code-point mapping; `REPR` of an integer outside the scalar-value range is
Report-undefined and fails with class `undefined value` (§7).

3.2 Standard characters (RR 10.2.1): `null character` = `REPR 0`; `blank` = `REPR 32`;
`flip` = `"T"`; `flop` = `"F"`; `errorchar` = `"*"` **(provisional)**.

3.3 Source files are UTF-8 without byte-order mark; a malformed sequence is a lexical error.
Transput of `CHAR` values on external text files is UTF-8 by default; the channel
determines other encodings **(provisional)**.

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
newline, and `" # $ % & ' ( ) * + , - . / : ; < = > @ [ \ ] ^ _ | ! ? ~`, plus the cent sign
(U+00A2) as a comment symbol and U+23E8 (⏨) as an exponent mark. Any other character
outside comments and denotations is a lexical error (`E-LEX-100`). Base characters are the
Unicode code points of these characters.

4.2 **Stropping regimes.** UPPER stropping is the default: bold words are contiguous
upper-case letters and digits, tags are lower-case letters and digits. POINT stropping
(`.BEGIN`) is accepted by option; in POINT stropping tags may use either case and are
folded to lower case. The GNU "SUPPER" regime (lower-case reserved words, including the
standard-prelude mode indications `STRING`, `COMPL`, `BITS`, `BYTES`, `SEMA`, `FILE`,
`CHANNEL`, `FORMAT`; bold tags with an initial capital) is accepted as a compatibility regime
for ga68 sources only; it is not part of either PA/68 profile. RES stropping is not
implemented **(provisional)**.

4.3 **Typographical display features.** Spaces, tabs, carriage returns and newlines may
appear between any two symbols. Inside a tag they are insignificant: `rec db query`,
`recdbquery` and a tag broken over a line end denote the same tag. Underscores inside a tag
are stropping, not content (`foo_bar` is `foobar`); a tag shall not begin with an
underscore. A comment terminates a tag. Inside a numeral, spaces and tabs may separate its
symbols (`1 000`, `1 e 5`, `16r ff`); newlines may not **(provisional)**. Bold words contain
no display features; digits after the first bold letter are bold digits; underscores inside
a bold word are accepted and ignored **(provisional, a deviation from the Standard Hardware
Representation kept for ga68 compatibility)**.

4.4 **Comments and pragmats.** Comment forms: `# … #`, `¢ … ¢`, `CO … CO`, `COMMENT …
COMMENT`; a comment ends at the next occurrence of its own opening symbol and does not nest.
Pragmat forms: `PR … PR`, `PRAGMAT … PRAGMAT`. Unknown pragmats are diagnosed, not ignored.

4.5 **Denotations.** Real denotations have the forms of RR 8.1.2 with exponent marks `e`,
`E`, `\` or `⏨`; a point requires a following digit (`.5` is a denotation, `5.` is not).
Bits denotations use the radices 2, 4, 8 and 16 with the radix digits `0`–`9` and `a`–`f`
(lower case, since upper-case letters are bold). `LONG` and `SHORT` prefixes are separate
symbols.

4.6 **Operators (RR 9.4.2.1).** Monads are `% ^ & + - ~ ! ?`; nomads are `> < / = *`. A
dyadic operator is a monad or nomad, optionally followed by one nomad, optionally followed
by `:=` or `=:`. A monadic operator is a monad optionally followed by a nomad. `=` alone is
the equals symbol; `:=`, `:=:` and `:/=:` are not operators. The bold alternatives `IS`,
`ISNT` and `AT` (`@`) are recognised.

4.7 **gnu-compatibility mode.** Only when explicitly enabled, and never under either PA/68
profile, the lexer additionally accepts: radix-10 bits denotations, nestable `{ … }`
comments (string denotations inside them are skipped), nestable `NOTE … ETON` comments, `'`
as a brief `OF`, and `\` followed by a line end as a continuation inside a string
denotation. These exist to lex the GNU Algol 68 test corpus and are not representation
choices of PA/68.

---

## 5. Profiles (Foundation §0.3, §1.7)

5.1 A compilation unit declares its profile with a pragmat at its start:
`PR profile report PR` or `PR profile extended PR`. Without the pragmat the unit is in the
Report profile. The command line may not change a unit's declared profile.

5.2 In the extended profile the bold words `DPAR`, `ASYNC`, `AWAIT`, `SNAPSHOT`, `FUT` and
`PURE` are reserved (Foundation §1.7). In the Report profile they are ordinary indications.

5.3 The profile of every unit is recorded in its compilation artifact and interface file;
imports across profiles follow Foundation §1.7 and the module facility document.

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
| S4 | order of the primary and the actual parameters of a call (RR 5.4.3) | the primary first, then the parameters in source order |
| S5 | order of the destination and the source of an assignation (RR 5.2.1.2) | destination first, then source |
| S6 | order of the `FROM`, `BY` and `TO` units of a loop (RR 3.5) | `FROM`, `BY`, `TO`; each elaborated once before the first iteration |
| S7 | order of the bounds in an actual declarer and of the indexers of a slice (RR 4.6, 5.3.2) | source order |
| S8 | order of the operands of an identity relation (RR 5.2.2) | left before right |
| S9 | elaboration of the declarations and units of a collateral declaration (`INT a = 1, b = 2`) | source order |

`PAR` clauses are not covered: their constituents require concurrent progress (Foundation
§4.2). Programs whose outcome depends on concurrent progress of S1 constituents are category
4 (Foundation §4.1).

---

## 7. Report-undefined situations (Foundation §0.7, §8.8)

| Situation | Detection | Policy | Failure class |
|---|---|---|---|
| scope violation not excluded statically | dynamic scope check at ascription, assignation and routine or name publication | program failure | `scope` |
| subscript or trimmer outside the bounds | dynamic check unless proven unnecessary | program failure | `bounds` |
| row assignation with mismatching bounds to a non-flexible name | dynamic check | program failure | `bounds` |
| integral overflow (any size, including the `LONG LONG` bound) | hardware flag or software check | program failure | `integral overflow` |
| real overflow, invalid operation, real division by zero | IEEE flags | default `trap`: program failure; option `ieee` (§9): infinities and NaNs propagate | `real exception` |
| integral division by zero (`%`, `%*`, `MOD`, `OVER`) | check | program failure | `division by zero` |
| dereferencing `NIL` | check unless proven unnecessary | program failure | `nil dereference` |
| use of an undefined value where detected (`SKIP`-initialised storage, `REPR` out of range, invalid `CHAR` in transput) | where the representation allows detection; storage generated inside deterministic bodies is initialised to all-zero bits (Foundation §5.12.2) | program failure | `undefined value` |
| `BIN` of an integral value not representable in the bits width | none | yields the low-order bits (not promised to Report programs) | — |
| every live logical task blocked on semaphores with no pending transput, future or external event (Foundation §4.3) | runtime | program failure naming the blocked positions | `deadlock` |
| zero step in `DPAR FOR` (Foundation §5.6) | runtime | failure of the deterministic body | `loop step` |
| stack, heap, task, file or channel exhaustion (§10) | runtime, where practicable | controlled program failure | `resource exhaustion` |
| a false `assert` contract (observability companion O-4.3) | runtime, when the `assert` check is enabled | program failure | `assertion` |
| internal inconsistency detected by the runtime | runtime | program failure | `implementation` |

A program failure terminates all logical tasks, completes pending output on the standard
files and emits the diagnostic (Foundation §8.8). Programs reaching any of these situations
are category 4 or 5 (Foundation §10.4) and obtain no compatibility guarantee.

---

## 8. Memory model (Foundation §4.4)

8.1 Inseparability width W = 64 bits. Together with §2.5 this makes every elementary
assignment and dereferencing inseparable.

8.2 Default mode: SC-IA (Foundation §4.4.3) for both profiles. Accesses to potentially
shared locations compile to sequentially consistent atomic operations (Foundation §4.4.4).

8.3 Relaxed mode: `PR memory model relaxed PR` in a unit, or the command-line option
`--memory-model=relaxed` for a whole program **(provisional spelling)**. Its use is recorded
in every affected artifact and reported by the toolchain; executions under it are category 6
and never Report-compatible (Foundation §4.4.5). It is never a default.

---

## 9. Floating-point policy (Foundation §5.12.3)

| Item | Choice |
|---|---|
| formats | §2.3: binary32, binary64, binary128, software `LONG LONG REAL` |
| rounding | round to nearest, ties to even; no runtime rounding-mode changes |
| rewrites | none that change values: no fused multiply-add contraction, no reassociation, no excess precision, subnormals preserved |
| `sqrt` | correctly rounded for every format |
| other RR 10.2.3.12 functions | one documented implementation per function and format, identical bits in every execution mode; initially the C library's functions compiled without builtin folding **(provisional until native, correctly rounded implementations exist)** |
| conversions | correctly rounded: widening, `ENTIER`, `ROUND`, denotations, `whole`, `fixed`, `float` |
| exceptions | default `trap` (failure class `real exception`); `PR real exceptions ieee PR` selects `ieee` for a unit **(provisional spelling)**; the selection is recorded in the artifact |
| reductions in extension libraries | fixed association trees depending only on bounds (Foundation §5.12.3 item 7) |

---

## 10. Resource limits (Foundation §8.7)

All values are design targets to be replaced by measured limits before the first release
**(provisional)**.

| Resource | Limit | Exhaustion behaviour |
|---|---|---|
| stack of the user task | operating-system limit (8 MiB default on Linux) | failure, class `resource exhaustion` |
| stack of a logical task (`PAR` constituent, deterministic child, future) | 256 KiB initial, growable to 64 MiB | failure, class `resource exhaustion` |
| heap | available virtual memory | failure, class `resource exhaustion` |
| simultaneously existing logical tasks | 1 048 576 | failure, class `resource exhaustion` |
| worker threads | 1 to number of processors, default number of processors | option, not a failure |
| open files and channels | operating-system limit | transput event, not a failure |
| row dimensions | 32 | static error |
| row elements per dimension and total elements | `max int` | failure, class `bounds` or `resource exhaustion` |
| nesting depth of the source (brackets, clauses) | 4096 | static error |

---

## 11. Dependencies

| Dependency | Role | Status |
|---|---|---|
| Linux on x86-64 | first and only supported target | fixed |
| C compiler (GCC) and the C runtime library | stage-0 and stage-1 code generation; `libc` for system calls through the foreign interface | until the native backend exists |
| libquadmath | `LONG REAL` arithmetic and functions in the C backend | until native |
| Rust toolchain, stable, `extern "C"` only | hardware-level runtime layer (threads, synchronization, stacks, memory, signals) and the collector core | permanent (decision D2) |
| GNU Algol 68 (GCC ≥ 17) | compiles stage 0 only | bootstrap only |
| Algol 68 Genie | test oracle for transput, formats and `PAR` | development only, never a runtime dependency |
| external devices | standard input, output and error as text channels; files by path; no other devices | fixed |

A compiled program depends at run time only on `libc`, the PA/68 runtime, and, until the
native backend exists, libquadmath.

---

## 12. Implementation status (stage 1, 2026-11-06)

The compiler built by itself through the C backend (`doc/bootstrap.md`, `doc/cabi.md`) and the
reference engine implement this manifest with these documented deviations, all recorded as
decision D18 and to be removed by the native runtime (plan Milestones B and C):

| Item | Specified | Stage 1 |
|---|---|---|
| §2.1 integral sizes | 16/32/64/128/arbitrary | every size is 64-bit two's complement; `L max int` = 2^63 − 1 for every length |
| §2.2 bits, bytes | 16/32/64/128/256; bytes of 8..128 characters | every `BITS` size is 64 bits; `BYTES` is not provided |
| §2.3 reals | binary32/64/128, software `LONG LONG REAL` | every size is binary64 |
| §2.4 enquiries | derived | `int width` 19, `real width` 15, `exp width` 3 for every length; `lengths` and `shorths` 3 |
| §3.1 `REPR` out of range | failure `undefined value` | not checked |
| §3.3 encodings | UTF-8 default, channels | UTF-8 only; standard input is line-buffered; binary transput stores the Report's book characters (`doc/transput.md`); `BYTES` is not provided |
| §7 undefined value | all-zero bits inside deterministic bodies | every storage starts as the zero pattern of its mode (D16: `CHAR` blank, rows `[1 : 0]`), everywhere |
| §7 real exceptions | `trap` | not detected (IEEE propagation) except `sqrt`, `ln`, `log` of invalid arguments and division by zero |
| §7 integral overflow | failure | detected by both engines (`+`, `-`, `*`, `**`, the assigning operators) |
| §9 `sqrt`, functions | correctly rounded, no folding | the C library's functions; C backend output is compiled with the C compiler's defaults |
| §10 limits | targets | the data stack of a program is 1 GiB (`doc/cabi.md`), row dimensions 6 in the C backend |
| §11 libquadmath | until native | not used (no binary128) |

Everything else in §§1, 3.4, 4, 5, 6 and 7 is implemented as written and exercised by the
corpora (`make check`).
