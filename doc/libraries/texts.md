# Texts and characters: `TEXTS`, `CHARS`, `ENCODINGS`, `CTEXTS`

A text is a row of characters, and a character is a Unicode code point. A text may be a `STRING`, a row with fixed
bounds, or a trim of either. The other modules are in [the overview](../libraries.md).

## Indices

- An index that a routine yields is an index of the text you gave, in that text's own bounds.
- `LWB s - 1` says "nowhere". That is 0 for a text that starts at one.

## Searching, counting and comparing: `TEXTS`

### The routines that search

The second column names what a C programmer knows.

| Routine | In C | Yields |
|---|---|---|
| `find_char (s, c)` | `memchr`, `strchr` | the first index at which the character `c` stands |
| `find_last_char (s, c)` | `memrchr`, `strrchr` | the last one |
| `count_char (s, c)` | | how often `c` stands in `s` |
| `find_in_set (s, set)` | `strpbrk`, `strcspn` | the first index at which any character of the text `set` stands |
| `find_not_in_set (s, set)` | `strspn` | the first index at which another character stands |
| `find_text (s, t)` | `strstr`, `memmem` | the first index at which the text `t` begins |
| `find_last_text (s, t)` | | the last one |
| `count_text (s, t)` | | at how many indices `t` begins |
| `places_of_char (s, c)` | | every index at which `c` stands, ascending |
| `places_of_text (s, t)` | | every index at which `t` begins, ascending |
| `first_difference (a, b)` | | the place, counted from one, at which the texts first differ; 0 if they are the same |
| `compare (a, b)` | `memcmp`, `strcmp` | -1, 0 or 1 for less, equal, greater |

```algol68 program
ACCESS TEXTS
BEGIN
  STRING line = "key = value = more";
  INT at = find_text (line, " = ");
  print ((line[: at - 1], "|", line[at + 3 :], newline));
  print ((whole (count_text ("aaaa", "aa"), 0), " ", whole (compare ("abc", "abd"), 0), newline))
END
```
```output
key|value = more
3 -1
```

### Overlapping and empty texts

- Occurrences that overlap count each: "aa" begins at three places of "aaaa".
- An empty `t` is found at `LWB s`, and by `find_last_text` at `UPB s + 1`. `count_text` and `places_of_text` find none.

### The order of texts

`compare` orders by code points. A text comes before a longer one that begins with it, and `first_difference` then gives
the place behind the shorter text.

### The cost of a search

- What a search looks at grows with the place it finds, not with the length of the text.
- `count_char`, `places_of_char` and the others that need the whole text look at all of it.
- `find_text` tries every index. In the worst case it does as many comparisons as the product of the two lengths.

## Cutting, joining and replacing: `TEXTS`

### The routines that make texts

What C has as `strtok`, `strsep` and `strcat`, and the shell as `tr`:

| Routine | Yields |
|---|---|
| `split (s, c)` | the texts between the characters `c` |
| `split_text (s, t)` | the texts between the occurrences of the text `t` |
| `lines (s)` | the lines of the text, without their newline characters |
| `words (s)` | the longest stretches without white space |
| `join (parts, t)` | the parts one behind the other, with `t` between each two |
| `replace_char (s, old, new)` | the text with every character `old` made `new` |
| `replace_text (s, old, new)` | the text with every occurrence of `old` made `new` |
| `translate (s, from, to)` | every character of `from` made the one at the same place of `to` |

```algol68 program
ACCESS TEXTS
BEGIN
  [] STRING fields = split ("ann,,bob", ",");
  print ((whole (UPB fields, 0), " ", join (fields, "/"), newline));
  print ((join (words ("  two   words "), "+"), newline));
  print ((replace_text ("aaaa", "aa", "b"), " ", translate ("cabbage", "abc", "xyz"), newline))
END
```
```output
3 ann//bob
two+words
bb zxyyxge
```

The results start at one.

### Separators

- `split` yields one text more than there are separators. Two separators side by side, or one at an end, give an empty
  text.
- `split_text` and `replace_text` take occurrences from left to right. An occurrence that begins inside the one before
  it is none.
- An empty `t` cuts nowhere, and an empty `old` replaces nothing.

### Lines and words

- `lines` takes the character with code 10 as the end of a line. What stands behind the last one is a line, if there is
  anything. An empty text has no lines.
- White space is what Unicode calls so, 25 characters. `is_space` of `CHARS` knows the same ones.

### Translating

In `translate` the first place of a character in `from` counts. A character that has no partner in `to` stays.

## Characters and their case: `CHARS`

### The version of Unicode

`CHARS` answers for every Unicode character. `unicode_version` names the version of the standard that the module
follows, 18.0.0.

### Classes and case

| Routine | In C | Says or yields |
|---|---|---|
| `is_alpha`, `is_lower`, `is_upper` | `iswalpha`, `iswlower`, `iswupper` | the properties Alphabetic, Lowercase, Uppercase |
| `is_digit` | `iswdigit` | a decimal digit of any script |
| `is_xdigit` | `iswxdigit` | that, or a hexadecimal digit |
| `is_alnum` | `iswalnum` | `is_alpha` or `is_digit` |
| `is_space` | `iswspace` | the property White_Space |
| `is_blank` | `iswblank` | a space of any width that separates words, no end of a line; or a tabulation |
| `is_punct` | `iswpunct` | punctuation; symbols such as `+` are none |
| `is_cntrl` | `iswcntrl` | a control character |
| `is_graph` | `iswgraph` | an assigned character that is no space, no control and no surrogate |
| `is_print` | `iswprint` | `is_graph` or `is_blank`, and no control |
| `to_upper (c)`, `to_lower (c)` | `towupper`, `towlower` | the character in the other case, or itself |
| `upper_text (s)`, `lower_text (s)` | | the whole text in upper or lower case |

```algol68 program
ACCESS CHARS
BEGIN
  STRING street = "stra" + REPR 223 + "e";
  print ((upper_text (street), " ", whole (UPB street, 0), " ", whole (UPB upper_text (street), 0), newline))
END
```
```output
STRASSE 6 7
```

### Case and the length of a text

- `upper_text` and `lower_text` may change the length of a text: the German sharp s becomes two letters, a ligature its letters.
- `to_upper` and `to_lower` give one character for one.

### Languages

- A Greek capital sigma at the end of a word becomes the final form of the small sigma.
- Nothing depends on a language. The special rules for Turkic languages and Lithuanian are not applied.

## Texts as bytes: `ENCODINGS`

### The routines for UTF-8

`ENCODINGS` turns texts into UTF-8 and back. A byte is a `BITS8`.

| Routine | In C | Yields |
|---|---|---|
| `utf8_of (s)` | `wcstombs`, `c32rtomb` | the bytes of a text |
| `utf8_length (s)` | | how many bytes those are |
| `text_of_utf8 (b)` | `mbstowcs`, `mbrtowc` | the text that the bytes stand for |
| `count_utf8_characters (b)` | | how many characters that text has |
| `is_utf8 (b)` | | whether the bytes are well-formed UTF-8 |
| `ill_formed_utf8_at (b)` | | the first index at which they are not; `LWB b - 1` if they are |

```algol68 program
ACCESS ENCODINGS
BEGIN
  STRING word = "caf" + REPR 233;
  [] BITS8 bytes = utf8_of (word);
  print ((whole (UPB word, 0), " ", whole (UPB bytes, 0), " ", text_of_utf8 (bytes) = word, newline));
  [] BITS8 cut = bytes[1 : 4];
  print ((is_utf8 (cut), " ", whole (ill_formed_utf8_at (cut), 0), " ", whole (count_utf8_characters (cut), 0), newline))
END
```
```output
4 5 T
F 4 4
```

### Faulty bytes

`text_of_utf8` never fails. Where bytes are not well formed, the text has the replacement character `REPR 65533` for
each faulty stretch. Ask `is_utf8` if you must know.

One faulty stretch is

- a byte that can begin nothing;
- the beginning of a sequence that breaks off, as far as it goes.

### Well-formed bytes

Well formed is what the Unicode Standard says:

- no sequence longer than needed;
- no surrogate, and nothing above U+10FFFF;
- no byte missing.

No bytes at all are well formed.

## Texts for C functions: `CTEXTS`

A C function takes a text as a pointer to bytes that end with a zero, and gives one back in the same way. `CTEXTS`
converts both ways, with UTF-8 as the encoding.

### The routines for C

| Routine | Yields |
|---|---|
| `c_string (s)` | a name of a new row with the bytes of the text and a zero behind them |
| `c_text_at (p)` | the text at a handle (`FOREIGN`) that a C function gave; the empty text for the null handle |
| `c_bytes_at (p, n)` | `n` bytes from the handle on; none for the null handle |
| `c_text_in (bytes)` | the text in a row that a C function has filled, up to the first zero or the end of the row |

```algol68 program
ACCESS CTEXTS
BEGIN
  PROC (REF BITS8, REF BITS8, INT32) INT32 c_setenv = NEST C "setenv";   { int setenv (const char *, const char *, int) }
  PROC (REF BITS8) FOREIGN c_getenv = NEST C "getenv";                    { char *getenv (const char *) }
  c_setenv (c_string ("GREETING")[1], c_string ("good day")[1], SHORT 1);
  print ((c_text_at (c_getenv (c_string ("GREETING")[1])), newline))
END
```
```output
good day
```

### Giving a text to a C function

- A parameter `char *` has the mode `REF BITS8`. Give it the name of the first byte, `c_string (s)[1]`.
- Write the subscript there. It lends the function the whole row on every engine.
- The function sees the text end at a null character inside it.

`spec/foreign_interface.md` describes the calls of C functions.

### The error number behind a call

Many C functions say by their result that they have failed, and leave the reason in `errno`.

| Routine | What it does |
|---|---|
| `c_errno` | yields the number that the program's last call of a C function left |
| `clear_c_errno` | sets it to 0, for a function whose result alone does not tell an error, such as `strtol` |
| `c_error_text (n)` | yields the C library's text for a number |

```algol68 program
ACCESS CTEXTS
BEGIN
  PROC (REF BITS8) INT32 c_chdir = NEST C "chdir";   { int chdir (const char *) }
  IF c_chdir (c_string ("/no/such/directory")[1]) < SHORT 0 THEN
    INT error = c_errno;
    print ((whole (error, 0), ": ", c_error_text (error), newline))
  FI
END
```
```output
2: No such file or directory
```

Read it before the next call of a C function, before transput, and before the program waits for a task: [how long the
number holds](../foreign.md#when-a-c-function-reports-an-error).

### Which of them are pure

`c_text_in` is. The others are not, so a deterministic body cannot call them.

## Using them well

### Texts in variables

Most of these routines get a copy of a text that is in a variable, at every call.
[Rows and texts in variables](../libraries.md#rows-and-texts-in-variables) shows how to avoid that.

### Which routines use several workers

- Searching, counting, cutting and translating a long text is shared by as many workers as there are.
- `join`, `replace_text` and `utf8_of` make their result with one worker.

## How this is checked

- `tests/lib` has the tests: `texts`, `pieces`, `chars`, `encodings`, `ctexts` and `flat_rows`.
- `make check-lib` also compares `CHARS` with the files of the Unicode Character Database and with Python, and
  `ENCODINGS` with Python's decoder and encoder.
