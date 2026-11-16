# The extension libraries

Foundation §9.4 introduces extension libraries through the library prelude, separated from the Report
environment and never adding an overload that changes Report-profile operator identification. They live
in `rt/lib/` as modules: `ROWS`, `PARALLEL` and `RANDOM`, and the first modules of the Standard Library
Corpus, `KERNELS`, `TEXTS` and `CHARS` (the library of PA/68 text of our own that offers what the C library offers,
its routines choosing by the size of their arguments how to work). A library is never linked implicitly: a program names the modules it
uses in an `ACCESS` clause, and the compiler finds them by their names (below). Everything they export is
`PURE`, so it is usable inside deterministic bodies.

## How a module is found

A module that a unit accesses and that no unit given to the compiler defines is looked for
(`spec/modules.md` §6; every tool that reads a program does it, the interactive engine at every input).
The module `ROWS` is the file `rows.a68` or `rows.a68.md` (its base name: the indicant in lower case) that
defines it, the first one in these directories:

1. the working directory,
2. the directory of the program,
3. the directories of the options `-I DIR` and `-L DIR`, as they were given,
4. the directories of the environment variable `PA68_LIB`, separated by colons,
5. the library of the installation: the directory `lib` beside the directory of each prelude
   (`rt/lib` beside `rt/prelude/standard.a68`).

```
pa68nc --prelude rt/prelude/standard.a68 prog.a68 -o prog      # prog.a68: ACCESS ROWS, PARALLEL BEGIN … END
pa68run --prelude rt/prelude/standard.a68 -I ../mylib prog.a68
```

A file of that name which holds something else is passed over (a program `rows.a68` that accesses `ROWS`
finds the library's). A module found is PA/68 text, like a prelude; the modules it accesses are looked for
in turn. A module is checked like the program: its declarations are no standard facilities, so a pure
routine or a deterministic body applies a variable, routine or operator of a module under the same rules as
one of the program's own (`doc/purity.md`). A module that nobody defines is the error `E-MOD-2`, which lists the directories searched; modules
found that access each other in a cycle are `E-MOD-8`. A module may still be given as a prelude
(`--prelude rt/lib/rows.a68`): what is given is not looked for. Given or found, a module is seen through
access clauses alone: what it publicizes (`PUB`) is visible in the clause behind `ACCESS` and nowhere else,
and what it accesses for itself is not passed on unless its own `ACCESS` says `PUB` (`spec/modules.md` §3.5,
§4.2; until 2026-11-13 a unit saw every declaration of the units before it).

## When a module is elaborated

A module is elaborated by the access clause that names it, not before the program (`spec/modules.md` §3.4,
after Lindsey and Boom; since 2026-11-14). `ACCESS A, B BEGIN … END` invokes `A` and then `B`, and before each
the modules that its own text accesses and that are not invoked yet; when the clause between `BEGIN` and `END`
has yielded, the modules are revoked in the inverse order, and a module that has a postlude (`POSTLUDE` before
`FED`) has it elaborated then. A module that no access clause names is never elaborated, though its file was
given.

```
MODULE LOG = DEF print (("log opened", newline)); PUB INT lines := 0
             POSTLUDE print ((whole (lines, 0), " lines", newline)) FED
```

A jump out of an access clause, a jump to `stop` and a failure leave the modules without their postludes. PA/68
adds two ends that do elaborate them: a jump to the label `fin`, anywhere, and `stop` itself in a program whose
text holds the pragmat `PR stop: revoke PR`.

An access clause invokes its modules wherever it stands: in a routine at every call, in a loop at every turn,
and every invocation has storage of its own. `PROC twice = INT: ACCESS COUNTER (bump; bump)` yields 2 at every
call, with a prelude that prints "down" and a postlude that prints "up" you get a bracket around every call,
and in a recursion the brackets lie inside one another. What a module declares belongs to the invocation: a
name or a routine of it cannot be yielded out of the access clause (`F-scope`). The cheap form is still the
access clause around the program: its modules are elaborated once, their storage is laid out for the run and
their routines are called directly, where a module that is invoked anywhere else hands its declarations to
the clause at every invocation. What the implementation cannot do yet: an access clause that invokes and stands in the text
of a constituent of a parallel clause, of a format text or of a bound (`E-MOD-14`; write an access clause
around that, or a routine with the clause and call it there), and a mode of such a module whose bound
declares, loops or holds a routine text, applied outside the module. Between two invocations the run watches
the lifetimes: a routine or a name of a module invoked later (the second of one access clause; a module
that accesses another) cannot be kept by a variable of the one invoked before it (`F-scope`). And a routine
text that you write in the access clause and hand to the module itself has the lifetime of your clause, also
when it applies nothing but what the module declares.
A module need not be a file. `MODULE Counter = DEF INT n := 0; PUB PROC bump = INT: n +:= 1 FED` may stand
among the declarations of any range: in the program, in a routine, in a loop, in the prelude of another
module. It is seen in that range (also before its text), hides a module of the same name from a file, and
its text may use what the ranges around it declare: a module declared in a routine reads the routine's
parameters. Every access clause of the range invokes it anew. A module may publicize a module (`PUB MODULE
Counter = DEF ... FED` in its prelude): whoever accesses the outer one may access `Counter`, each access
clause invoking it anew inside the outer module's invocation. What is not there yet: a module declared at
the prompt of a session (`E-MOD-15`).
In a session of `pa68i` a module is elaborated when an input first accesses it and stays for the session. Not
there yet either: the module map, interface files and separate compilation.

## The platform record (in the standard prelude)

A routine that decides by the size of its argument how to work (serially, in parallel, past the caches) needs a few
facts about the machine it runs on, at run time: a library is compiled once and runs on more than one machine. The
standard prelude holds them as a value, `pa68_platform`, of the mode

```
MODE Pa68Platform = STRUCT (INT cache_line,              # bytes #
                            [1 : 3] INT cache_size,      # the data or unified cache of level 1, 2, 3 in bytes; 0: none #
                            [1 : 3] INT cache_sharers,   # the processors that share one cache of that level; 0: none #
                            INT processors);             # the processors on line #
```

read from the system when the prelude is elaborated (Linux: `/sys/devices/system/cpu`; about sixty microseconds of
a program's start), with the values of the generic processor where a system reports nothing (a line of 64 bytes,
32 KiB and 512 KiB for one processor, no third level, one processor). This is all the tune-in a program does: the
tune file of `pa68tune` is the compiler's, and what cannot be read is measured by the kernel that needs it (the long
copy measures in how many workers it gains from). The text that reads the record is PA/68 (`rt/prelude/platform.a68`),
one for every engine, so the engines agree on it. It is a value: a `PURE` routine and a deterministic body may read
it (`cache_line OF pa68_platform`). The names are the implementation's and no part of the Report's environment; no
result of a program may depend on these values, only its time.

## `ROWS` (`rt/lib/rows.a68`): elementwise operations and scalar broadcasting

| Export | Modes | Meaning |
|---|---|---|
| `+ - * /` | `([] REAL, [] REAL) [] REAL` | elementwise; the result keeps the left operand's bounds |
| `+ - *` | `([] INT, [] INT) [] INT` | elementwise |
| `+ - * /` | `([] REAL, REAL)`, `(REAL, [] REAL)` (no `REAL / [] REAL`) | scalar broadcasting |
| `+ - *` | `([] INT, INT)`, `(INT, [] INT)` (`-` only with the row first) | scalar broadcasting |
| monadic `-`, `ABS` | `[] REAL`, `[] INT` | elementwise |
| `WIDEN`, `ENTIER`, `ROUND` | `[] INT → [] REAL`, `[] REAL → [] INT` | elementwise conversions |

Effects: none beyond the element operations' own (integral overflow under the check, real exceptions).
Failure classes: `bounds` when the right operand is shorter than the left.

## `PARALLEL` (`rt/lib/parallel.a68`): deterministic parallel algorithms

| Export | Modes | Tree |
|---|---|---|
| `map_real`, `map_int`, `map_real_int` | `([] M, PURE PROC (M) N) [] N` | one child per element (`DPAR FOR`) |
| `reduce_real`, `reduce_int` | `([] M, PURE PROC (M, M) M f, M unit) M` | `f` over a balanced binary tree: the range split so that the first (n + 1) OVER 2 of its n elements are on the left, recursively; the unit for an empty row |
| `sum_real`, `sum_int`, and `real_plus`, `real_times`, `real_max`, `real_min`, `int_plus`, `int_max`, `int_min` | | the reductions of the standard operations |
| `scan_real`, `prefix_sums` | `([] REAL, PURE PROC (REAL, REAL) REAL) [] REAL` | inclusive prefixes with the same tree: the prefixes of each half, the right ones combined with the left half's total |
| `sort_real`, `sort_int` | `([] M) [] M` | merge sort, the halves as `DPAR` children, a serial stable merge |

**Tree parameters** (Foundation §5.12.3 item 7): the shape of every tree is a function of the number of
the operand's elements alone (a row with negative bounds reduces as the same values do at bounds from one;
until X19 the midpoint was `(lo + hi) OVER 2`, which rounds towards zero, and a reduction of a row with
negative bounds never ended). The trees of one to four elements are written out in the library and the
sums have trees of their own with `+` in place, so a reduction calls no routine for every element:
`sum_real` of 8 million elements takes 0.39 s with one worker (1.42 s before; the plain loop 0.19 s) and
0.12 s with 16. `parallel_leaf` (1024) is the size below which the halves are elaborated serially in the
same shape; it is a performance parameter and changes no result. Floating-point reductions therefore
yield the tree's association, not the left-to-right one, and are reproduced bit for bit by every engine
(`tests/lib/parallel.a68` compares `sum_real` with the tree evaluated by hand).

## `KERNELS` (`rt/lib/kernels.a68`): searching, counting and listing over a range of indices

The routines that work on long rows are few kernels in many clothes. A kernel knows nothing of the row or its
mode: its caller gives it a *piece routine*, which answers for one piece of the index range with a plain loop
over the elements, and the kernel decides by the size of the range how to work. A short range is one call of
the piece routine, where the caller stands; a long one is cut into leaves that tasks take (`DPAR FOR`, which
sizes its chunks by what a leaf costs).

| Export | Mode | Yields |
|---|---|---|
| `first_where` | `(INT lo, hi, leaf, PURE PROC (INT, INT) INT first_in) INT` | the least index in `lo .. hi` that `first_in` finds, `hi + 1` for none; `first_in (l, h)` yields the least index in `l .. h` at which the caller's condition holds, any index above `h` for none |
| `last_where` | the same with `last_in` | the greatest such index, `lo - 1` for none; `last_in (l, h)` yields the greatest in `l .. h`, any index below `l` for none |
| `count_where` | the same with `count_in` | the sum of what `count_in (l, h)` yields for the pieces: for how many indices the condition holds |
| `places_where` | `(INT lo, hi, leaf, PURE PROC (INT, INT) [] INT places_in) [] INT` | every index in `lo .. hi` that `places_in` finds, ascending, as a row from one on; `places_in (l, h)` yields the indices in `l .. h` at which the condition holds, ascending |
| `leaf_of` | `(INT element_bytes) INT` | the indices a piece routine takes at once: half the first-level cache of the machine (`pa68_platform`) in elements of that size, 256 at the least |

The results are indices and counts, which do not depend on how a range is cut: the leaf is a matter of time
alone, so it may come from the platform record. A search must not look at the whole range when the answer is
near its start, and tasks cannot tell each other that one has found it; so `first_where` takes the range in
blocks, a first leaf in place and then each time a block as long as all that has been looked at, cut into
leaves that are searched at once. With the answer at the p-th index fewer than 2 p + leaf indices are looked
at, however long the range (`tests/lib/kernels.a68` gives the kernels piece routines that fail when they are
asked beyond that). `last_where` is its mirror image; `count_where` and `places_where` cut the whole range at
once. The leaves of `places_where` yield rows of different lengths (a `DPAR FOR` whose bodies yield rows), which
are put one behind the other in the order of the leaves: the row yielded depends on the row searched and not
on the cut.

## `TEXTS` (`rt/lib/texts.a68`): searching, counting, comparing, cutting and making texts

A text is a row of characters, each a code point: a `STRING`, a row of fixed bounds, a trim of either. An index
yielded is an index of the text given, in its own bounds; `LWB s - 1` says that there is none (0 for a text
whose bounds begin at one).

| Export | C library | Yields |
|---|---|---|
| `find_char (s, c)`, `find_last_char (s, c)` | `memchr`, `strchr`; `memrchr`, `strrchr` | the least, the greatest index at which `c` stands |
| `count_char (s, c)` | | how often `c` stands in `s` |
| `find_in_set (s, set)`, `find_not_in_set (s, set)` | `strpbrk`, `strcspn`; `strspn` | the least index at which a character of the set stands, or one that is not of it; a set is a text |
| `find_text (s, t)`, `find_last_text (s, t)` | `strstr`, `memmem` | the least, the greatest index from which on `t` stands in `s`; an empty `t` stands at `LWB s` and at `UPB s + 1` |
| `count_text (s, t)` | | at how many indices `t` begins (occurrences that overlap are counted each) |
| `first_difference (a, b)` | | where two texts first differ, counted from one: 0 for the same text; one more than the shorter text when it is the beginning of the longer |
| `compare (a, b)` | `memcmp`, `strcmp` | -1, 0 or 1: the order by code points, a shorter text before a longer one that begins with it |

All are `PURE` and usable in deterministic bodies. Each is a piece routine with a plain loop, given to a
kernel; a set's characters below 256 are held as a table, so a common set costs one look a character.
`find_text` tries every index at which the text may begin (a character compared first): its worst case is the
product of the two lengths, as for a plain search; the patterns of a later module compile to automata.

A text taken from a variable is a value from the call on, as any row passed to a routine is, and the engines
make that true by copying it: a search of a long text in a variable costs a copy of the text first. Who
searches one long text many times holds it as a value (`[] CHAR t = text`) and passes that. Passing the
variable's own storage where nothing could tell the difference was built and withdrawn again (X25, in the
ROADMAP's next items).

Ten calls over a text of 64 million characters with the answer at its end, seconds, beside other load on the
machine (2026-11-11; the text held as a value; one worker runs the piece routine as the plain loop does):

| Routine | plain loop | 1 worker | 4 | 16 | 64 |
|---|---|---|---|---|---|
| `find_char` | 1.12 | 1.40 | 0.37 | 0.12 | 0.07 |
| `find_text`, six characters | | 1.42 | 0.36 | 0.12 | 0.07 |
| `find_in_set`, four characters | | 1.92 | 0.50 | 0.16 | 0.07 |
| `count_char` | | 1.20 | 0.32 | 0.10 | 0.04 |
| `find_char`, the text in a variable (copied at every call) | | 1.95 | 0.81 | 0.54 | 0.50 |

`tests/lib/texts.a68` checks every routine against a plain loop written in the test: short texts in every
combination, texts whose bounds do not begin at one, sets with characters beyond the table, a text held by
a variable that changes between the calls, and a text of 40 000 characters with what is looked for at its
first place, where leaves of a search end and begin, at its end and nowhere. Three defects put into the
kernels (a later hit taken for the first, a piece one index short, a piece left out of a count) fail both
tests.

### Texts made of texts

What the C library has as `strtok`, `strsep` and `strcat`, and what it leaves to its caller: lines, words,
replacing, translating. A result has its bounds from one on.

| Export | C library | Yields |
|---|---|---|
| `places_of_char (s, c)`, `places_of_text (s, t)` | | every index at which `c` stands, or from which on `t` stands (occurrences that overlap are listed each), ascending |
| `split (s, sep)` | `strtok`, `strsep` | the texts between the characters `sep`: one more than `sep` stands in `s`, empty ones where two stand side by side or at an end |
| `split_text (s, sep)` | | the same for a text `sep`, its occurrences taken from left to right; an empty `sep` cuts nowhere |
| `lines (s)` | | the texts that end with a newline (code 10), without it, and what stands after the last one, if anything does; an empty text has no line |
| `words (s)` | | the longest stretches without white space: the property White_Space of the Unicode Character Database, 25 code points, written out in the module (the same set as `is_space` of `CHARS`, which the check of that module compares for every code point) |
| `join (parts, sep)` | `strcat` for many | the parts one behind the other, `sep` between each two |
| `replace_char (s, old, new)` | | `s` with every character `old` made `new` |
| `replace_text (s, old, new)` | | `s` with every occurrence of the text `old` made `new`, the occurrences taken from left to right; an empty `old` changes nothing |
| `translate (s, from, to)` | `toupper`, `tolower` for two fixed tables; `tr` | `s` with every character that stands in `from` made the character at the same place of `to`; the first place counts, a character without a place in `to` stays |

How they work, which decides what they cost. The places at which a text is cut come from `places_where`. The
parts are copied by a `DPAR FOR` over the parts, which takes many short parts together. A text made character
by character (`replace_char`, `translate`) is a `DPAR FOR` over its characters with the rule in place: one pass,
each character put where it belongs (`translate` holds the characters below 256 as a table, as the sets do).
`words` finds the beginnings and the ends of the words by two passes of the kernel; its test for white space
is written out where it is used, because a routine called for every character costs more than the search.
`join` and `replace_text` make their result in one pass by the worker that calls (the occurrences of
`replace_text` are found by the kernel first): several tasks cannot put characters into one result, since a task
writes to nothing it shares. Making the result in leaves by tasks and copying the leaves behind each other
was built and measured: it takes the memory twice, and getting the memory from the system is what a long
result costs (a row of 128 MB takes 0.11 s before a character is copied), so it was slower with one worker
and no faster with many. A piece shorter than 24 characters is copied by a loop: the assignation of a row
costs 75 ns whatever its length, which is what the loop takes for about that many.

A text of 32 million characters (words of five letters, a newline in the place of every eighth blank), held
as a value; seconds, the program that only makes the text taken off (0.33 s; the least of three runs each,
2026-11-12, so a hundredth is the resolution):

| Routine | 1 worker | 4 | 16 | 64 |
|---|---|---|---|---|
| `places_of_char`, 4.7 million places | 0.23 | 0.08 | 0.06 | 0.04 |
| `split` at the newlines, 667 thousand parts | 0.19 | 0.06 | 0.03 | 0.02 |
| `lines` | 0.19 | 0.05 | 0.03 | 0.01 |
| `words`, 5.3 million | 0.75 | 0.33 | 0.22 | 0.22 |
| `replace_char` | 0.09 | 0.02 | 0.01 | 0.01 |
| `translate`, three characters | 0.10 | 0.02 | 0.01 | under 0.01 |
| `replace_text`, 3.9 million occurrences of two characters made three | 0.58 | 0.37 | 0.32 | 0.33 |
| `join` of the 667 thousand lines | 0.13 | 0.12 | 0.12 | 0.12 |
| a plain loop that counts the words | 0.10 | | | |
| a plain loop that makes the text of `replace_char` | 0.21 | | | |

`words` is held by its five million parts, each a row of its own to get; `replace_text` and `join` by the one
row of their result.

`tests/lib/pieces.a68` checks every routine against a plain loop written in the test: every text of up to four
characters over a letter, a separator, a blank and a newline, texts that overlap themselves, texts whose bounds
do not begin at one, characters beyond the table, and a text of 14 000 characters with separators where leaves
meet and at its ends (the reference engine at its first stage keeps a kilobyte for every turn of a loop, so
the text is no longer than tasks need). Sixteen defects put into copies of the two modules, one at a time
(leaves stitched in the wrong order, the last index of a leaf not looked at, a word cut where two leaves meet,
a part that begins at its separator, occurrences that overlap all taken, a part of `join` without its
separator, the end of a replaced text lost, and others), all fail the test.

## `CHARS` (`rt/lib/chars.a68`): the classes of characters and their case

What the C library has in `ctype.h` and `wctype.h`, for every code point: a character is a code point, so the
routines know all of Unicode. `unicode_version` names the version of the Unicode Character Database they are
of (18.0.0).

| Export | C library | Yields |
|---|---|---|
| `is_alpha`, `is_lower`, `is_upper` `(CHAR c) BOOL` | `iswalpha`, `iswlower`, `iswupper` | the properties Alphabetic, Lowercase, Uppercase |
| `is_digit`, `is_xdigit`, `is_alnum` | `iswdigit`, `iswxdigit`, `iswalnum` | a decimal number of any script; that or a hexadecimal digit; alpha or digit |
| `is_space`, `is_blank` | `iswspace`, `iswblank` | the property White_Space; a space separator or the tabulation |
| `is_punct`, `is_cntrl` | `iswpunct`, `iswcntrl` | punctuation (no symbols); a control |
| `is_graph`, `is_print` | `iswgraph`, `iswprint` | assigned and neither space, control nor surrogate; graph or blank, no control |
| `to_upper`, `to_lower` `(CHAR c) CHAR` | `towupper`, `towlower` | the simple case mapping, a character for a character |
| `upper`, `lower` `([] CHAR s) STRING` | | the full case mapping of a text: a character may become several, and the capital sigma becomes the final sigma where it ends a word |

The classes are those the Unicode regular-expression report gives the C library's names (UTS #18, Annex C, the
standard column). `upper` and `lower` are the Standard's default case conversions (3.13, toUppercase and
toLowercase): the sharp s becomes two capitals, a ligature its letters, the dotted capital I an i with a dot
above; the one condition of the mappings that is no matter of a language, Final_Sigma, is applied (a cased
letter before the sigma, with only characters between that case ignores, and none after it in the same way; a
character that is both cased and ignored is passed over, as the Unicode Consortium's own library passes over
it). Nothing depends on a language: the mappings for Lithuanian and the Turkic languages are not made.

The tables are a module of their own, `CHARTABLES` (`rt/lib/chartables.a68`), generated by
`rt/lib/gen_chartables.py` from the files of the database (`make chartables`; `contrib/download_prerequisites`
fetches the files into the prerequisite cache): the classes as rows of ranges, the simple mappings as pairs of
rows, the full mappings where they differ. They are Unicode's data and are used under the Unicode License V3,
whose notice lies beside them (`rt/lib/UNICODE-LICENSE.txt`). The rows are written as lines of text that the
module unpacks when it is elaborated: as displays of fifteen thousand numbers they cost every program that
accesses `CHARS` 0.6 s of its compilation (3.9 s through C), as text 0.3 s. For the code points below 8192
(Latin, Greek, Cyrillic and the other scripts up to Greek Extended) `CHARS` makes rows with an element each
when it is elaborated, so that a character of them costs one look; beyond, the ranges are halved.

A text of 32 million characters, held as a value; seconds, the program that only makes the text taken off
(the least of three runs each, 2026-11-12):

| Routine | 1 worker | 4 | 16 | 64 |
|---|---|---|---|---|
| `upper`, Latin letters | 0.25 | 0.06 | 0.02 | 0.01 |
| `upper`, Greek letters | 0.25 | 0.07 | 0.03 | 0.02 |
| `lower`, Greek letters with 5.3 million capital sigmas | 0.68 | 0.18 | 0.06 | 0.04 |
| `upper`, Latin letters with 32 thousand sharp s (the text grows: made in one pass) | 0.59 | 0.35 | 0.30 | 0.29 |
| a plain loop with `to_upper` | 0.26 | | | |
| a plain loop that counts with `is_alpha` | 0.15 | | | |

With the ranges halved for every character beyond Latin-1, as it was first built, the Greek text took 2.4 s
with one worker.

Tests. `tests/lib/chars.a68` runs on every engine: the seven-bit characters against the rules of the C library's
plain setting written in the test, characters of other scripts and the full mappings written out, long texts
against a loop over their characters. `tests/tools/chars-check.py` (in `make check-lib`) takes every code point,
on a compiled engine: `tests/tools/chardump.a68` writes what the modules say (the classes as ranges, every
mapping, three sets that show the final sigma from outside, the white space of `words`), and the tool compares
it (1) with what it derives itself from the files of the database of the tables' version, reading them with its
own code and deriving Alphabetic, Lowercase and Uppercase from the general categories and the primary
properties instead of the derived file the generator reads; and (2) with Python, for which the tables are
generated anew for the version of Python's `unicodedata` (16.0.0 here): the general categories, Lowercase and
Uppercase, the full mappings of every character and the final sigma. Both need the files in the cache and say
so when they are not there. Fifteen defects put into copies of the modules, the tables and the generator, one at
a time, all fail the tool.

## `ENCODINGS` (`rt/lib/encodings.a68`): texts as bytes and bytes as texts

UTF-8 writes every code point of a text as one to four bytes. A text is a row of characters, each a Unicode
scalar value; a byte is a `BITS8`.

| Export | C library | Yields |
|---|---|---|
| `utf8_of (s)` | `wcstombs`, `c32rtomb` | the bytes of the text, from one on |
| `utf8_length (s)` | | their number |
| `text_of_utf8 (b)` | `mbstowcs`, `mbrtowc` | the text the bytes stand for, a `STRING`; U+FFFD, the replacement character, for every maximal part of an ill-formed sequence |
| `utf8_characters (b)` | | the length of that text |
| `ill_formed_at (b)` | | the least index at which an ill-formed sequence begins, `LWB b - 1` when the bytes are well formed |
| `is_utf8 (b)` | | whether the bytes are well formed (no bytes are) |

All are `PURE`. Well formed is what table 3-7 of the Unicode Standard has: no longer form than a code point
needs, no surrogate, nothing above U+10FFFF, no byte missing. Bytes that are not well formed have a text all
the same, by the practice the Standard recommends and browsers follow: a byte that begins nothing is one
replacement character, and so is the beginning of a sequence that breaks off, as far as it goes (`E0 A0 41` is
U+FFFD and `A`; `ED A0 80`, a surrogate, is three of them). So `text_of_utf8` never fails, and who must know
asks `is_utf8`.

How they work. Where a unit begins (a sequence, or such a part of an ill-formed one) is decided by the three
bytes before a byte and the three behind it at most: a byte that is no continuation byte always begins one, and
a continuation byte does unless the unit of the nearest such byte before it reaches it. So a piece of a long row
finds its first unit by itself, and the numbers (`utf8_length`, `utf8_characters`, `ill_formed_at`) come from the
kernels, with as many workers as there are. `text_of_utf8` makes its text leaf by leaf, each leaf the units that
begin in it, by tasks, and puts the leaves one behind the other: that copies the text once more, which costs
little beside what reading a character costs. `utf8_of` counts first and then puts the bytes into the result in
one pass by the worker that calls, as the texts made of texts are made (above): a byte costs little. Both were
measured the other way too (below). A leaf is as many bytes as it is characters elsewhere: a piece of bytes
stands for at most so many characters.

A text of 32 million characters of one to four bytes each (80 million bytes), held as a value; seconds for a
call, from ten calls of a routine that yields a number and five of one that yields a row, the program that only
makes the text or the bytes taken off (the least of three runs each, 2026-11-12):

| Routine | 1 worker | 4 | 16 | 64 |
|---|---|---|---|---|
| `utf8_length` | 0.08 | 0.02 | under 0.01 | under 0.01 |
| `utf8_of` | 0.36 | 0.28 | 0.34 | 0.36 |
| `utf8_characters` | 0.43 | 0.13 | 0.04 | 0.01 |
| `is_utf8` | 0.45 | 0.13 | 0.04 | 0.02 |
| `text_of_utf8` | 0.75 | 0.38 | 0.24 | 0.22 |
| a plain loop that counts the bytes of the text | 0.06 | | | |
| a plain loop that counts the bytes that begin a character | 0.23 | | | |

`utf8_of` is held by the one pass that puts the bytes into its result, `text_of_utf8` by putting its leaves
together and by the memory of its result, which it gets twice. The two were measured the other way as well, a
single call each (which also gets its memory from the system for the first time): `utf8_of` in one pass 0.42 s
with one worker and 0.33 s with sixteen, in leaves by tasks 0.56 s and 0.25 s, a third more and a quarter less;
`text_of_utf8` in leaves 1.13 s and 0.35 s, in one pass after a count 1.51 s and 0.93 s. The engine's code for a
unit is plain (a routine called for every sequence of more than one byte, every value in the frame): a byte
read costs about five nanoseconds with one worker.

`tests/lib/encodings.a68` checks every routine against plain loops written in the test; the loop that reads
bytes goes by the Standard's table of forms, a row for each, where the module has a chain of conditions. Every
row of up to three bytes over fifteen bytes at the edges of the table's ranges and every row of four over seven
of them; bounds that do not begin at one; a row long enough for tasks whose sequences lie across the places
where leaves meet, with one byte changed there; and rows of four-byte sequences behind none to three single
bytes, so that on any machine a leaf begins with the second, the third and the fourth byte of a sequence.
`tests/tools/utf8-check.py` (in `make check-lib`) compares the module with another implementation, Python's
decoder and encoder: every row of one to four bytes over 23 bytes (292 560 rows), two thousand rows drawn by a
rule both sides have, four rows of 200 000 bytes whole and with bytes changed, and the bytes of every character
there is. Thirty-three defects put into copies of the two modules, one at a time (a longer form, a surrogate or a code
point above U+10FFFF taken, a wrong part of a sequence that breaks off, a piece that looks two bytes back or
begins a unit at its first byte, leaves put together in the wrong order, a text for C without its last byte,
and others): thirty-two fail a test, twenty-six of them both `tests/lib/encodings.a68` and the comparison with
Python; the one that does not (the zero behind a text for C never assigned) cannot show, since storage fresh
from the heap is zero on every engine.

## `CTEXTS` (`rt/lib/ctexts.a68`): texts as C has them

A C function takes a text as a pointer to its bytes, which end with a zero, and hands one back as such a
pointer into memory of its own (`spec/foreign_interface.md`). The bytes are UTF-8 here.

| Export | Yields |
|---|---|
| `c_string (s)` | a name of a row on the heap with the UTF-8 bytes of the text and a zero behind them |
| `text_at (p)` | the text at a handle (`FOREIGN`): the bytes up to the first zero, read by `text_of_utf8`; the empty text for the null handle |
| `bytes_at (p, n)` | `n` bytes of the C side's memory from the handle on; none for the null handle |
| `text_in (bytes)` | the text in a row a C function was lent to fill: up to the first zero, all of the row when it has none |

```algol68
ACCESS CTEXTS
BEGIN
  PROC (REF BITS8) FOREIGN c_getenv = NEST C "getenv";      { char *getenv (const char *) }
  PROC (REF BITS8, INT) FOREIGN c_getcwd = NEST C "getcwd"; { char *getcwd (char *, size_t) }
  print ((text_at (c_getenv (c_string ("HOME")[1])), newline));
  [1 : 4096] BITS8 buffer; c_getcwd (buffer[1], 4096);
  print ((text_in (buffer), newline))
END
```

The pointer a `char *` parameter takes is the name of the first byte: `c_string (s)[1]` where the hole's
parameter is `REF BITS8` (written as a subscripted row, which is also what makes the reference engine lend the
whole row; `spec/foreign_interface.md` section 12). A null character in the text ends it for the function. The
conversions are those of `ENCODINGS`, our own text; the two functions of the C library that read the C side's
memory (`strlen`, `memcpy`) are called under their own names. `text_at` and `bytes_at` call C and are no pure
routines; `text_in` is one.

`tests/lib/ctexts.a68` carries a text with characters of every length through the environment of the process
(`setenv`, `getenv`) and back, reads a text of the C library itself (`strerror`) and a row that `getcwd` filled,
and compares lengths with `strlen`; what it prints depends on no machine.

## `RANDOM` (`rt/lib/random.a68`): a seeded, value-returning generator

`Seed` is a `BITS` state, `Draw` a `STRUCT (Seed next, REAL value)`. `seed_of (INT)` makes a seed,
`next_seed` steps xorshift64* (BITS operations only: no integral overflow), `value_of` gives the state's
top 53 bits as a `REAL` in [0, 1), `draw` steps and yields both, `random_row (seed, n)` n values,
`nth_seed (seed, k)` the k-th successor. The Report's `random` and `last random` keep shared state and
are ineligible in deterministic bodies (`doc/purity.md`); this generator is usable there because its
state is a value. (The Report's generator is in the standard prelude: `next random (a)` steps the integer
that `a` names, `a := (a * 6364136223846793005 + 1442695040888963407) MOD (max int + 1)`, and yields its top
53 bits as a real in [0, 1); `random` is `next random (last random)`, RR 10.5.1.b, and `last random` starts
at `ROUND (max int / 2)`, RR 10.5.1.a. Assigning to `last random` repeats a sequence, on every engine.)

## Tests

`make check-lib` runs `tests/lib/*.a68` under the three engines against shared goldens; the tests name no library
file, the modules are found by their names. It also verifies that `rt/lib/chartables.a68` is the generated text and
runs the comparison of `CHARS` with the Unicode Character Database (above), when the cache has the files, and that of `ENCODINGS` with Python's UTF-8. `make check-workers` runs them on the compiled engines with 1, 4 and
128 workers and reads the pool's report for `KERNELS` and `TEXTS`: the long ranges were searched, cut and made by tasks. `tests/mod` holds the tests of the search itself (modules beside a
program, in a directory of `-I` and of `PA68_LIB`, a Markdown module, a missing module, a cycle).
`tests/run/platform.a68` checks what the platform record must say on every machine and reads it in a pure routine
and a parallel loop; `tests/run/platform_values.a68` prints its values, on which the differentials compare the
engines.
