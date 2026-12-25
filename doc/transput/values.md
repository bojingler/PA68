# Values in transput

Which text a number has, which number a text has, how values are stored in binary, and what a list of values is taken
apart into.

## Numbers that are written

`whole`, `fixed` and `float` make their digits from the exact value of the number and round once. A tie goes away from
zero.

- `fixed (0.5, 0, 2)` is `.50`, without a zero before the point.
- Where the width is too small, places behind the point are given up first: `fixed (123.456, 5, 3)` is ` +123`. Where
  the part before the point does not fit either, the text is all `*`.
- Each size has the digits of its own value: a `SHORT REAL` those of its 24 bits.

### What `print` and `put` do with them

- A number has the width of its mode, with its sign. A blank stands before it, except at the start of a line.
- It stands whole on one line. Where the rest of the line is too short, the next line is taken. A number wider than a
  line fails with `F-transput`, and the line-end routine is not asked.
- A complex number is its real part, a blank and `I`, and its imaginary part.

## The digits of pictures

A picture writes the digits that `fixed` and `float` give. So formatted and formatless output of a value agree:

```algol68 program
BEGIN
  printf (($ zd.3d l $, 2.6675));
  print ((fixed (2.6675, 0, 3), newline));
  printf (($ d.d l $, 2.25));
  printf (($ +d.16d e+3d l $, 1.0e-300))
END
```
```output
 2.667
2.667
2.3
+1.0000000000000000e-300
```

2.6675 is written with 2.667, because the `REAL` lies a little below the tie. 2.25 is a true tie.

- What is written with 17 significant digits is read back as the same `REAL`. A `SHORT REAL` needs 9, a `LONG REAL` 21.
- A rounding that makes a new digit takes one power of ten more.

### Values that are no number

An infinity, or a result that is undefined, has no digits under a picture. It is a value error. Such values arise only
where the [check of real results](../options.md#the-checks) is off.

## Numbers that are read

### Integers

An integer beyond its mode is a value error. The least and the greatest value of every size can be read.

### Reals

A real is the correctly rounded value of its text. A tie goes to the even neighbour.

| Read into | Rounded to |
|---|---|
| `SHORT SHORT SHORT REAL` | 2 significant bits |
| `SHORT SHORT REAL` | 4 |
| `SHORT REAL` | 24 |
| `REAL` | 53 |
| `LONG REAL`, `LONG LONG REAL` | 64 |

- A text that rounds beyond the largest value is a value error, and the name keeps its value.
- A text nearer to zero than half the smallest value is zero.
- An exponent that no `INT` holds is a value error, whatever its sign.

The interpreter of the bootstrap stage reads a `LONG REAL` as binary64.

### Complex numbers

A complex number of any size is its first part, the mark `I` or `i`, and its second part. Spaces may stand before it and
around the mark.

```algol68 program
BEGIN
  FILE f;
  STRING text := "1.5 I -2  0.25i3";
  associate (f, text);
  COMPL z;
  SHORT COMPL w;
  get (f, (z, w));
  print ((fixed (RE z, 0, 2), " ", fixed (IM z, 0, 2), newline));
  print ((fixed (RE w, 0, 2), " ", fixed (IM w, 0, 2), newline))
END
```
```output
1.50 -2.00
.25 3.00
```

- Each part is rounded to its size and given to its name when it is read, the first before the mark is asked for.
- A part that its size cannot hold leaves its name as it was. The other part is read all the same, and the routine for
  value errors is called once, behind both.
- Two reals without a mark are a character error, whose suggestion is `I`.
- Under a format a complex number takes one picture: a complex pattern, or `g`.

### Structures of two reals

A structure of two reals of one size, `re` and `im`, has a complex mode (RR 10.2.2.f). So it is read with the mark, and
takes one picture. With other field names it is read as two reals.

### Bits values

Without a format the truth values of a bits value are read one by one, each as a `BOOL` is: spaces before one are passed
over, and a line that has ended is left.

- Each truth value stands in its place of the name when it is read. A routine that leaves by a jump leaves them there.
- Under a bits pattern a digit is one to four bits, by the radix. Digits for more bits than the size has are a value
  error, and the name keeps its value.
- A value whose first bit is set is written and read as every other. The Report goes through an integer of the size,
  which has no value for it.

## `string_to_real` in the GNU layer

With `--gnu` a program has `string_to_real (s, r)`, `string_to_long_real` and `string_to_long_long_real`. They yield
whether `r` was given a value. There is no `string_to_int`.

| Place in `s` | What it is |
|---|---|
| `s[1]` | the sign: `"+"`, or anything else for minus |
| from `s[2]` | digits, with a point or without one |
| `^` | the times-ten mark; behind it the exponent, which begins with its sign |

A digit is `0` to `9`, `a` to `f` for ten to fifteen, or a blank for zero. So `e` is a digit and no exponent.

- The value is correctly rounded from all digits.
- Another character, or a value beyond the largest, yields `FALSE`, and `r` stays as it was.
- An empty text fails with `F-bounds`.

### Where GNU Algol 68 differs

Its programs leave the exponent out, round at every digit, and keep no more digits than `real_width`. They take a blank
and an unknown character for -1, and yield `TRUE` with an infinity beyond the largest value.

## Binary transput

`put_bin`, `get_bin`, `write_bin` and `read_bin` store a value as characters of the book (RR 10.3.6):

| Value | Characters |
|---|---|
| an integer, or bits | the bytes of its own size, 1, 2, 4, 8 or 16, the least significant first |
| a real | the bytes of its format: 1 for the two smallest sizes, 4, 8, or 16 for `LONG REAL`, of which six are zero |
| a complex number | two reals of its size |
| a truth value | 1 |
| a character | 4, its code point |
| a row of characters | 4 for each |

- No count stands before a row: the row that is read into says how many.
- Binary transput is possible on books in memory and on files opened by their name, not on the standard input and
  output.
- A file gets these characters as UTF-8. So such files are for PA/68 alone.
- Beyond the end of the book `get_bin` calls the routine for the logical end.

### Bytes that end a line or a page

A character 10 or 12 of a value ends a line or a page of the text when the book is read in again: when a file is opened,
or a string associated.

Binary transput takes it for the character it is.

- `get_bin` gives it, and `put_bin` replaces it. No event routine is called there.
- The text transput sees the lines and pages, and the positions count them.
- What `put_bin` replaces changes the lines and pages when the text is read in the next time.
- On an output stream too such a byte takes the place of a character, behind `backspace` or `set_char_number`.

### Positions noted before the close

Once a value holds a character 10 or 12, a position noted before the book is closed is another place after the next
opening.

So use `set` with positions noted since the same opening. After the next one read the book in order.

### Ends that the program makes

The end of a line or a page that `newline` or `newpage` makes is no character. `get_bin` passes it and calls its event
routine, as `get` does.

Once the book is closed and read in again, such an end is a character of the text as every other.

The same holds for the end of a line that `establish` bounds, where a value goes over it. So establish a file for binary
values without bounds: `establish (f, name, stand_back_channel, 0, 0, 0)`.

### The two smallest reals

These formats have numbers behind every exponent and no infinity. So every byte of a number is read as that number.

A value of these sizes that is not finite exists only without the check of real results. It is written as the pattern
that the larger of the two formats has for no number, and read as no number.

## Searching a text

`char_in_string (c, i, s)` and `string_in_string (t, i, s)` yield `TRUE` where they find it, and put its place into `i`. A
`NIL` for `i` is allowed: then the place is not kept.

## What a list is taken apart into

A row, a structure, or a name of one in the list of `print` or `read` is taken as its elements or fields, in their order
(RR 10.3.2.3).

```algol68 program
BEGIN
  STRUCT (INT number, STRING name) entry = (7, "seven");
  [] INT row = (1, 2, 3);
  printf (($ 3(d ","), d "=", 5a l $, row, entry))
END
```
```output
1,2,3,7=seven
```

### Names that are read into

A name of a row or a structure becomes the names of its elements or fields. So does each such name that a row, a structure
or a united value in the list holds:

```algol68 program
BEGIN
  MODE Point = STRUCT (INT x, y);
  Point a, b; INT n;
  STRING text := "1 2 3 4 5"; FILE f; associate (f, text);
  [] REF Point corners = (a, b);
  get (f, (corners, n));
  print ((whole (x OF a, 0), whole (y OF b, 0), whole (n, 0), newline))
END
```
```output
145
```

PA/68 takes the whole list apart before the routine is called. A name of a row or a structure must not be `NIL` there (RR
10.3.2.3.c).

One that is `NIL` fails with `F-nil-dereference` at its place in the program. Nothing of the list has been read:

```algol68 fails F-nil-dereference
BEGIN
  MODE Point = STRUCT (INT x, y);
  REF Point nowhere = NIL; INT n;
  read ((n, nowhere))
END
```

A `NIL` name of a number, a character, a truth value or a string fails when its turn comes, behind what was read before
it.

### `BYTES`

A `BYTES` value is taken as its row of characters (RR 10.2.2.h). So `print` writes all `bytes_width` of them, also the
null characters behind a short text. `read` fills the row, and a picture needs as many `a` frames.

## How this is checked

- `make check-lib` reads and writes generated numbers and compares them with exact rational arithmetic: ties, their
  neighbours, and the ends of the range.
- It draws operations on books of every kind, too, and compares what binary transput gives with a model of the book
  (`tests/tools/bookops-check.py`).
- `tests/run`: `realread`, `expframe`, `realdigits`, `read_int_ends*` and `gnu_string_to_real`.
- `tests/transput`: `binary*`, `binsizes`, `bytes`, `fmtround`, `readreal`, `short_reals_input`, `compl_input`,
  `every_size*`, `bits_input`, `fail_compl_*`, `fail_bits_digits` and `fail_binary_*`.
