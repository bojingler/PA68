# Transput: files, print and formats

PA/68 has the Report's transput (RR 10.3): `print` and `read`, `put` and `get`, formats, binary transput, files,
channels and event routines. This page has the outline, and the chapters have the rules.

## A first example

```algol68 program
BEGIN
  STRING text := "3 4 5";
  FILE f;
  INT sum := 0;
  associate (f, text);
  on_logical_file_end (f, (REF FILE g) BOOL: GOTO done);
  DO INT k; get (f, k); sum +:= k OD;
done:
  printf (($ "the sum is " zd l $, sum))
END
```
```output
the sum is 12
```

## Names

The Report's names are written with underscores: `stand_out`, `on_line_end`, `set_char_number`, `put_bin`. `new_line` is
`newline`.

## The chapters

| Your question | Chapter |
|---|---|
| Which file do I need, and where may it be read, written and set? | [Files, books and positions](transput/files.md) |
| When is an event routine called, and what does its answer do? | [Event routines](transput/events.md) |
| What may a format say, and when is a picture used? | [Formats](transput/formats.md) |
| Which text does a number have, and how is it read back? | [Values in transput](transput/values.md) |
| When does another process see the output, and what does a read find? | [Streams](transput/streams.md) |
| How is it made? | [Inside transput](transput/inside.md), [Inside formats](transput/pictures.md) |

## Straight to a subject

| Subject | Section |
|---|---|
| a book that is written and read | [Books on the stand back channel](transput/files.md#books-on-the-stand-back-channel) |
| a routine that yields `TRUE` | [An event routine that changes nothing](transput/events.md#an-event-routine-that-changes-nothing) |
| the digits a picture writes | [The digits of pictures](transput/values.md#the-digits-of-pictures) |
| steps back in a line that is written | [The line of an output stream](transput/streams.md#the-line-of-an-output-stream) |
| output that comes late | [When the lines are written](transput/streams.md#when-the-lines-are-written) |
| a full device | [When the output cannot be written](transput/streams.md#when-the-output-cannot-be-written) |
| pipes, bytes that are no UTF-8, a file read while it is written | [When a file is read](transput/streams.md#when-a-file-is-read) |

## What goes wrong, and how it is told

| Code | When | Status |
|---|---|---|
| `F-transput` | the Report calls it undefined, or the system refuses a write | 1 |
| `F-event-not-mended` | an event routine yields `TRUE` and has changed nothing, or a format begins again and ends again with nothing changed | 1 |
| `F-scope` | a file keeps a row, a string, a routine or a format that has ended | 1 |
| `E-SYN-46` to `E-SYN-50` | the text of a format is wrong; told by the compiler | |
| `E-EFF-2` | transput inside a deterministic body; told by the compiler | |

The message of `F-transput` says what was wrong, for example `backspace at the start of a line`.

`establish` and `open` do not fail. They yield a number that is not 0:
[What the call yields](transput/files.md#what-the-call-yields).

## What PA/68 adds to the Report

| Addition | Where |
|---|---|
| `associate` with a name of a `STRING` | [A string as a book](transput/files.md#a-string-as-a-book) |
| `flush (f)` | [`flush`](transput/streams.md#flush) |
| a size of 0 or below in `establish`: no bound | [Pages and lines](transput/files.md#the-sizes-of-an-established-book) |
| the pictures without a pattern behind the last value are written at once | [Pictures and values](transput/formats.md#pictures-and-values) |
| the books of files left open are written at the end | [Files left open](transput/files.md#files-left-open) |

## How this is checked

- `tests/transput` has the Report's cases and `tests/run` those that touch the rest of the language. They run on every
  engine.
- `make check-lib` compares reading and writing of numbers with exact arithmetic, and bounds what transput costs.
- `make check-writes` is the other end of a program's pipes and terminals.
- What each test holds is in [Inside transput](transput/inside.md#what-holds-it) and
  [Inside formats](transput/pictures.md#what-holds-it).
