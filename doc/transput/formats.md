# Formats

What the text of a format may say, when its pictures are used, and what happens at the ends of lines, collections and
formats.

```algol68 program
BEGIN
  printf (($ "x = " 3d, ", y = " -d.2d l $, 7, -3.14159));
  printf (($ "<" 2 (d, x) ">" l $, 1, 2));
  printf (($ c ("no", "yes") l $, 2))
END
```
```output
x = 007, y = -3.14
<1 2 >
yes
```

## The text of a format is checked

The compiler checks the text of a format against the syntax of RR 10.3.4. It tells the first mistake of a text, where it
stands:

| Code | What is refused | For example |
|---|---|---|
| `E-SYN-46` | two patterns in one picture; a picture or a collection without a comma before it | `$ d x b $`, `$ 2 (d) d $` |
| `E-SYN-47` | a literal behind a literal | `$ "ab" "cd" $`; write `$ "ab" 1"cd" $` |
| `E-SYN-48` | a frame that is not well formed | `$ s3d $`, `$ 3r4d $` |
| `E-SYN-49` | the moulds of a pattern | `$ 3z+ $`, `$ d.d.d $` |
| `E-SYN-50` | choice, format and general patterns, and dynamic replicators | `$ c ("a", x) $` |

Brackets that do not pair are `E-SYN-3`, and a character that no format has is `E-LEX-107`.

### Frames (`E-SYN-48`)

- The replicator stands before the suppression: `3sd`, not `s3d`.
- Sign, point, exponent, complex and boolean frames take no replicator.
- Sign, boolean and radix frames take no suppression, nor do the zero frames of a sign mould.
- A radix is 2, 4, 8 or 16.
- A replicator or a suppression needs a marker behind it, and a letter must be a marker.

### Moulds (`E-SYN-49`)

- Digit frames stand where digits are wanted: `$ 3z+ $` has none.
- A point needs digit frames, and there is one point.
- An exponent is an integral pattern.
- The two parts of a complex pattern are real patterns.

### Choices and widths (`E-SYN-50`)

- The alternatives of `c` and `b` are literals; `b` has two, `c` at least one.
- `f` has its clause.
- `g` has one, two or three [widths](#widths), with commas between them.
- A dynamic replicator has one clause.

### What is taken

The syntax also allows what may surprise:

- an empty picture: `$ , , l $` or `$ 2 () $`;
- a collection without a replicator: `$ (d, x) $`;
- an insertion before any frame, also before a sign: `$ +d "e" e "+" +d $`.

## Pictures and values

A value takes the next picture that has a pattern. Pictures without one are written on the way.

Behind the last value of a call, the pictures without a pattern that follow are written at once. That is an addition of
PA/68: `printf ($ "hello" l $)` writes its line.

A picture with a pattern waits for the next value, which may come in another call:

```algol68 program
BEGIN
  printf ($ "head" l, d ";" l $);
  print (("between", newline));
  printf (7)
END
```
```output
head
between
7;
```

### Dynamic replicators

`n (unit)` is called when the picture is taken, before any part of it is written. So output that the unit writes comes
first.

| The picture | It is taken |
|---|---|
| with a pattern | by the value |
| without one | on the way to the next pattern, or [behind the last value](#pictures-and-values) |

The replicators are called in the order of the text:

```algol68 program
BEGIN
  PROC two = INT: (print ("~"); 2);
  printf (($ "[" n (two) (d) "]" l $, 1, 2))
END
```
```output
~[12]
```

- The replicator of a collection is called before the insertion in front of the collection is written.
- The replicators inside a collection that is repeated no times are not called.
- A picture with a pattern that no value takes calls none of its replicators.

A replicator that applies what an inner range declares gives its format the scope of that range:
[Routines of a format](events.md#routines-of-a-format).

### Clauses without parentheses

In a text in upper stropping `BEGIN ... END`, `IF ... FI`, `CASE ... ESAC` and an access clause may stand behind `n`, `f`
and `g` without parentheses:

```algol68 program
BEGIN
  BOOL wide = TRUE;
  printf (($ n IF wide THEN 5 ELSE 3 FI d l $, 42))
END
```
```output
00042
```

An access clause goes on to the end of the clause that stands in it: `$ n ACCESS Sizes (width) d $`.

In every other stropping (`--supper`, `--point`, a Markdown source) such a clause is written in parentheses, as it may be
in upper stropping too.

### Collections of no times

A collection whose replicator is 0 or below is passed over: its pictures take no value and write nothing. The insertions
in front of it and behind it are written all the same.

```algol68 program
FOR n FROM -1 TO 2 DO printf ($ "<" n (n) ("-") ">" l $) OD
```
```output
<>
<>
<->
<-->
```

### Choice patterns

On output only the replicators of the chosen literal are called, then those of the insertion behind the choice.

On input the literals are tried in turn, until one is found. The replicators of every literal that is tried are called.

### Widths

A general pattern `g` with one, two or three widths writes a number as `whole`, `fixed` or `float` does. Each width is a
unit (RR 10.3.4.10.1.b to d).

One clause alone in the parentheses may also declare, have several units or be a brief choice, as in those of `n` and
`f`. That is an addition of PA/68. It is one width, whatever commas it has:

```algol68 program
BEGIN
  INT k = 2;
  printf (($ g (INT a = 1, b = 5; a + b) l $, 7));
  printf (($ g (k | 5, 7) l $, 7));
  printf (($ g ((INT a = 1, b = 7; a + b), 2) l $, 1.25))
END
```
```output
    +7
     +7
   +1.25
```

Beside another width such a clause has its own parentheses, as in the last line. Without them `$ g (b | 5 | 6, 2) $`
is `E-SYN-100`, and `$ g (INT a = 1; a, 2) $` is `E-SYN-34`.

### Format patterns

`f (unit)` takes the pictures of the format that the unit yields. The insertion behind it is written when that format
has ended.

## The end of a line

A format makes no newline of its own. Where a line has ended the line-end routine is called. Where the line is still
ended behind it, the next character fails with `F-transput`:

```text
writing beyond the end of the line
reading beyond the end of the line
```

So put an `l` where a line is to end, or give the file a line-end routine that makes a newline.

Behind the last character of a stream that ends without a newline, the routine for the logical end is called:
[A last line without a newline](streams.md#a-last-line-without-a-newline).

The alignment `x` and the general pattern `g` move to the next line as `put` does.

| Book | The length of a line |
|---|---|
| the standard output, `open`, `create`, a string, `establish` where the size of a line is not above 0 | no bound for the last line |
| `establish` with a number of characters, rows of characters | bounded |

Pages are different: behind the last line of a page a format goes on on the next page.

## The end of a format

Where a value finds no picture left, the routine given to `on_format_end` is called. Where there is none, or it yields
`FALSE`, the format begins again.

It is the format that the file has then, from its first picture on. So a routine may give the file a format and yield
`FALSE`, also where it has written values with it.

A value may wait for a pattern that the format does not have:

- `$ "a" $` is repeated without end, as the Report has it.
- `$ 0 (d) $`, which writes nothing, and `$ $`, which is one empty picture, fail with `F-event-not-mended`, unless
  [the file has changed](events.md#a-format-that-begins-again).

## A format given while another is read

A routine of the program can give the file another format while a value is written: an event routine that writes a page
head with `putf`, or the unit of a replicator. Then this holds (RR 10.3.5.b, j, k):

- The picture that was taken is finished, with the insertions that end its collections. What followed it in the old
  format is not used.
- Where the insertion in front of a collection is being written, the collection is not entered.
- Where a replicator of a collection, or one of the insertion in front of it, is being called, that is a failure.

So write a page head with `put` and `whole`, or give the file its format again behind it.

### The failure

It is `F-transput`, "a routine of a collection has given the file another format". For a collection of no times a
replicator in the insertion behind it fails so too.

## A routine that transputs under its own format

The unit of a replicator may itself write under the same format, giving none. It then takes the next picture:

```algol68 program
BEGIN
  PROC inner = INT: (printf (9); 2);
  printf (($ n (inner) d ",", 3d ".", d "!" l $, 12, 5))
END
```
```output
009.12,5!
```

- A picture that was taken is not met again, also where such a unit is left by a jump.
- In a replicator of a collection, or of the insertion in front of it, that is not possible: "a routine of a collection
  transputs under its format, or was left by a jump".

## Where Algol 68 Genie differs

These differences are deliberate. PA/68 follows the Report's text, in the first rows RR 10.3.4.1.1.gg and jj.

| Case | PA/68 and the Report | Genie |
|---|---|---|
| `$+zd.11d$` with 3.14159 | `+ 3.14159000000` | ` +3.14159000000` |
| `$zd"-"zd"-19"2d$` with 180168 | `18- 1-1968` | `18-01-1968` |
| `$3z+.d$` with 0.25 | `   +.3` | `   .3` |
| the mark in a complex number | `I`; without a format with a blank before it; `i` is read too | `i`, and none without a format |
| a new format from `on_format_end` | taken | an error at run time |
| pictures without commas between them | refused | taken |
| literals side by side | refused | taken |
| an empty picture | taken | refused |
| an insertion between `e` and the sign behind it | taken | refused |

## How this is checked

- `tests/syntax/format.a68` has what the compiler takes, `format_bad.a68` what it refuses.
- `tests/transput`: `formats`, `pictures`, `format_routines`, `format_cursor`, `format_ahead`, `format_rest`,
  `format_choice*`, `format_no_times`, `format_given`, `format_line_end` and `format_restarts`, with the failing
  programs beside them.
- `tests/tools/a68g-diff.py` runs a program through PA/68 and Genie and shows the differences.
