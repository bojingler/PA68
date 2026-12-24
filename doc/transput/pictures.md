# Inside formats

How a format is represented and read, for whoever changes `rt/prelude/formats.a68`. What a program sees is in
[Formats](formats.md).

## A `FORMAT`

The Report leaves the representation open and hides the fields (RR 10.3.4.1.2). Here it is a structure of the mode
table, with three fields whose names cannot be written:

| Field | What it has |
|---|---|
| `$text` | the text of the format in canonical form |
| `$ints` | the routines of dynamic replicators and widths, in the order of the text (`[] PROC INT`) |
| `$formats` | the routines of the format patterns, in that order (`[] PROC FORMAT`) |

### The canonical text

The lexer makes it while it reads `$ ... $`:

- blanks and comments are left out;
- a dynamic replicator is the letter `n`, a format pattern `f`;
- widths `g (k, l)` give only how many there are.

### Its routines

The lowering makes a structure display: the text, and for each unit a routine without parameters (`rk fmt unit`).

Each routine is a child of the routine that owns the environ of its unit, and has its scope, as a routine text has. The
scope pass finds that environ for every unit apart. `pa68scope` prints it (`format unit`).

The scope of the `FORMAT` value is that of its newest unit. When a format is begun for a file its routines count as
primal, and a [witness](inside.md#witnesses) is taken for each.

## The checker and the reader

`check_format` in `src/syntax/parser.a68` checks the text, once the parser has read it without a mistake. A text with a
mistake in one of its clauses is not checked.

The reader in the prelude has a guard of its own: "a character of the format begins no picture". No text that the
checker takes should reach it.

## Two cursors

The text is read with one cursor into it and two into the rows of routines. In the Report every frame holds its routine,
so two things need care:

- A collection that is repeated no times is passed over, and so are its routines (`pa68_pass_over`).
- A format pattern takes its format from the state its picture was read in. That format may have been left before its
  last picture is written.

## Taking a picture

A picture is *taken* before it is *staticized*, as in the Report (RR 10.3.5.b, 10.3.5.1.a).

1. A dry reading finds where the picture ends and which routines it holds, and calls none.
2. The cursor moves behind the picture and the collections it ends. Their second insertions are noted with it
   (`extras`).
3. A format of a format pattern that is now at its end gives its level back.
4. Where a value takes the picture, it is staticized: its routines are called in the order of the text, the picture's
   before those of the extras.

So a routine that transputs under the same format finds the next picture. A picture without routines is what the dry
reading made.

### Insertions

An insertion that stands alone is taken in the same way (`pa68_take_insertion`).

### Collections

While the insertion in front of a collection and its replicator are staticized, the Report's `forp` is `skip`. Transput
under the same format is undefined there, also behind a jump out of such a routine.

### Pictures taken ahead

Behind the last value of a call a flush performs the pictures without a pattern, and takes the next one ahead. It is
staticized when a value comes.

- They are a stack in the formatting record. The outer flush keeps its picture on top of those its routines took, and a
  value takes the one on top.
- An association gives them all back, and their routines are never called.
- One whose staticizing is still to come holds its state, so a format begun meanwhile takes another.
- It is used where no format is open beyond the depth it was taken at: a pattern's format comes first.

### Choice patterns

A literal whose replicator is a routine is kept with its place in the text, and staticized where it is chosen. That
needs a frozen state of the picture's own, because a format begun meanwhile may write into the state.

Behind its replicators the mood is set again: they may have read the file.

The insertion behind the choice is staticized behind the literal, from a frozen state too (`pa68_waits`,
`pa68_rest_of`). Without routines nothing is frozen.

### Format patterns

`f` begins its format in the next state of the stack. The insertion behind it waits in the formatting record at that
depth, and is staticized with the picture that ends the pattern's format.

The second insertions of collections that the pattern's picture ends wait behind it. The Report's `putf` would lose
them.

## States

A format is read in a state (`Pa68FState`). States are used again, so three rules hold:

- A state from which a picture or an insertion is being staticized is marked busy. An association meanwhile makes new
  states, and the reader goes on with those it holds.
- Every write to a state stands before the call that may run the program's routines.
- Behind such a call the reader looks the state up again, or uses only what it holds.

### An association meanwhile

- Whoever is in the middle of a picture finishes it with the old states. The next picture is of the new format.
- Where the format-end routine has given the file another book, the search for a picture goes on with that file's
  format.

### Places

For [the state of a file](inside.md#the-state-of-a-file), `pa68_place` is the position in the text and the turns left of
the collections, of every open format where a format pattern is open. The values that passed through it are not
compared.

## Pictures that stay

Pictures, states and their rows are used again and not made for each value.

- Pictures are taken from spare ones and given back. A jump out of an event routine leaves one to the collector.
- A row that is full is replaced by one of twice the size, which stays. Such rows are names of fixed rows and never
  flexible, because names of their elements are kept.
- A literal is characters in its picture's store.
- The text of a value is written once into a row with a place for each frame, and given to the file at once where the
  line takes it.

### Pictures without routines

What a picture without routines is follows from the text alone. So it is staticized once and kept with its text
(`Pa68FText`).

- Texts are found through a table by a hash of their length and some characters, and compared.
- A text is kept once and never written over.
- A kept picture is shared, so it is never written. A reader that must add an insertion copies it first (`pa68_own`).

`tests/tools/piccost-check.py` holds that a picture is not read again for every value.

## Digits

The digits of a real come from `fixed`, and under an exponent frame from `float` (`pa68_standardized`). The Report's
`standardize` scales by ten and rounds at every step; that loses digits, and it never ends on an infinity.

No text in the prelude finds digits by arithmetic on the number.

## What a mode of the prelude costs

The native compiler names each descriptor by the mode's spelling, which is written out in full. The record of a file is
a parameter of every transput routine, so what its mode holds is spelled in all of them.

- The states and pictures have a record of their own (`Pa68Formatting`), found by a number.
- A state names its text by its number in a table, not by a name.

`tests/tools/toolcost-check.py` bounds what a compilation asks for.

## What holds it

| What | Tests in `tests/transput` |
|---|---|
| rows that grow, states and pictures used again, jumps | `pictures.a68` |
| cursors, and transput under the same format | `format_cursor.a68`, `fail_format_head*.a68` |
| pictures taken ahead | `format_ahead.a68`, `format_waits_pattern.a68` |
| kept pictures | `format_kept.a68` |
| choices | `format_choice_routines.a68` |
| insertions that wait | `format_rest.a68` |
| another format meanwhile | `format_given.a68`, `fail_format_given*.a68` |
| a collection of no times | `format_routines.a68`, `fail_format_no_picture.a68` |

The environs of the units are in `tests/scope/format_units.a68`.
