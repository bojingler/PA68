# Event routines

A file calls an event routine where transput cannot go on by itself: a line has ended, the text is at its end, a value
does not fit.

## The seven events

| Set by | Called where | Without a routine |
|---|---|---|
| `on_logical_file_end` | a read finds nothing more | failure |
| `on_physical_file_end` | a write stands behind the last page the book can have | failure |
| `on_page_end` | the page has ended | `newpage` |
| `on_line_end` | the line has ended | `newline`; under a format nothing |
| `on_format_end` | a value finds no picture left | the format begins again |
| `on_value_error` | a value does not fit its picture, or a text is no value of the mode | failure |
| `on_char_error` | a character is read that is not expected | failure |

A failure is `F-transput`, status 1. On output, the value that did not fit is first written as `put` writes it.

An event routine is set for one `FILE` value: [Copies of a `FILE`](files.md#copies-of-a-file). It stays set until
another is.

A routine that nobody gave, as a variable declared without one, is `F-undefined-value` where it is set. The file keeps the
routine it had.

## What the answer means

A routine yields `TRUE` where it has mended the situation. Then the file looks again, and calls it again while the
condition holds. `FALSE` asks for what happens without a routine.

```algol68 program
BEGIN
  [1 : 5] CHAR row;
  FILE f;
  associate (f, row);
  on_line_end (f, (REF FILE g) BOOL: (print ((row, "|")); reset (g); newline (stand_out); TRUE));
  put (f, "alphabet..")
END
```
```output
alpha|
```

### Events that `TRUE` settles

- **A value error**: `TRUE` passes the value over. A name that is read into keeps its value.
- When a value is read, a character that was read ahead has gone back before the routine for value errors is called. So
  the routine can read it.
- **A character error**: the routine gets the name of a suggestion, for example `"0"` where a digit is expected. With
  `TRUE` the suggestion is taken.
- A suggestion that is not expected either fails with `F-transput`. For a literal or an alignment that is read it is not
  looked at.
- **The logical end that `set` meets**: `TRUE` leaves the file at the logical end.

### The line end under a format

Under a format the line-end routine is called, and nothing makes a newline by itself:
[The end of a line](formats.md#the-end-of-a-line).

### A routine that uses its file

The routine may read, write and move, or give the file another book. Then the transput goes on, reading or writing as
before, with the book the `FILE` has now.

It may also close the file. Where it has given it no other book, what is still to be transput fails with `F-transput`,
"the file is not open".

## An event routine that changes nothing

A routine that yields `TRUE` and leaves the file as it was would be called for ever. The program fails there with
`F-event-not-mended`, status 1:

```algol68 fails F-event-not-mended
BEGIN
  [1 : 4] CHAR row;
  FILE f;
  associate (f, row);
  on_line_end (f, (REF FILE g) BOOL: TRUE);
  put (f, "alpha")
END
```

The message names the event and the place:

```text
the routine given to on line end yields TRUE and changes nothing of the file (page 1, line 1, character 5)
```

A routine that changes the file every time and never mends is called again every time.

### Which are not judged

The routines for value errors and character errors, and the one for the logical end where `set` calls it. Nothing is
asked again behind them.

### What counts as a change

- another position, or another logical end;
- anything written through the file, also where the routine comes back to where it was;
- another event routine, terminator or book;
- another format, or another place reached in the format.

### What does not count

- reading, or moving, and coming back;
- a value of no characters;
- a mood of the file alone: read, write, character or binary;
- the terminator or the routine that the file has, given again;
- a transput of no values under a format, or a format that has come round to the same place.

Two routines are the same where they are the same text over the same environ.

### The end of a stream

Behind `TRUE` a stream is asked for more input. So a routine may wait until a terminal, a pipe or a growing file has
another line.

Under a format, behind [a last line without a newline](streams.md#a-last-line-without-a-newline), more of that line will
do.

### The end of a format

For `on_format_end` only the format counts: a routine that yields `TRUE` must give the file another format. Otherwise
the program fails, whatever else the routine did:

```text
the routine given to on format end yields TRUE and gives the file no other format
```

- A routine that closes the file has given it no format, and so has one that gives it a book without a format.
- A routine that gives the file a book with a format goes on with that one.
- A new format that has ended too, before the value has found a picture, fails with `F-transput`.

### A format that begins again

Where the routine yields `FALSE`, or there is none, the format begins again. The program fails with
`F-event-not-mended` where

- the format comes to its end once more while the same value still waits for a picture, and
- nothing of the file has changed since the routine was called.

What changes the file is the same as [behind `TRUE`](#what-counts-as-a-change): a routine that reads and goes back has
changed nothing. The routine is not called for that second end.

```algol68 fails F-event-not-mended
printf (($ 0 (d) $, 7))
```

A variable of the program is no part of the file. So the program fails also where a replicator would yield another
number the next time.

#### What ends the comparison

- The value has been transput, also where it takes no room.
- A jump leaves the transput, out of the routine or out of a replicator or another event routine on the way.

The next value that meets the end begins a new comparison: the routine is called for it. A value that the routine itself
transputs has a comparison of its own.

## Where a failure is told

`F-event-not-mended` is told at the call in the program, for example that of `print`. Where calls stand inside each
other, as in an event routine that prints, it is the innermost one.

```text
prog.a68:6:3: error F-event-not-mended: ...
```

Two others name a place in the text of the standard prelude instead: `F-transput`, and the `F-scope` of a row, a string,
a routine or a format that a file keeps.

The `F-scope` of a routine or a format says [where it was set](#where-the-routine-was-set).

## An event routine must still have its environ

A routine may be set over any environ, also an inner one. Where the file calls it behind the end of that environ, the
program fails with `F-scope`:

```algol68 fails F-scope
BEGIN
  [1 : 4] CHAR row;
  FILE f;
  associate (f, row);
  PROC arm = VOID:
    BEGIN
      INT lines := 0;
      on_line_end (f, (REF FILE g) BOOL: (lines +:= 1; FALSE))
    END;
  arm;
  put (f, "alpha")
END
```

### Where the routine was set

The failure names the call that gave the file the routine, by its parenthesis. In the program above that is the call of
`on_line_end` in line 8:

```text
an event routine is called whose environ has ended; the routine set at prog.a68:8:19
```

- A copy of a file names the call that set the routine on the file it was copied from.
- Where the call stands in a module, or was an earlier input of a session, the place is the module's or that input's.

### Which environs end

| The routine applies | It ends |
|---|---|
| what a block or a routine declares | with the block, or where the routine returns or is left by a jump |
| a label of a clause that declares nothing | with the clause; when the clause is elaborated again, that is another environ |
| the control of a loop | with the loop; all turns are one environ |
| the identifier of a conformity alternative | with the unit of the alternative |
| only what the program's outermost range declares | with the program |
| nothing around it | never |

Behind a jump to `fin`, or a stop that revokes, all environs of the particular program have ended. Where a postlude's
transput calls a routine that was set over one of them, it fails.

### Routines of a format

The clauses in a format, such as that of a dynamic replicator, are kept by the file and judged in the same way, each by
its own environ. One of them may have ended while another still works.

A clause that needs nothing of the ranges around always works.

The failure names the call that gave the file the format, that of `putf` or `getf`, of `printf`, `writef` or `readf`.

The format that a [format pattern](formats.md#format-patterns) yields has the place of the format around it.

### A jump that comes too late

An event routine may jump, as in `GOTO done`. Two things can be wrong with the clause of the label. Both are `F-scope`,
and the message names the call that set the routine:

| The clause | The message |
|---|---|
| has ended | `an event routine is called whose environ has ended`, as for every such routine |
| is elaborated by another constituent of a parallel clause | `a jump to a label of a clause that another constituent of a parallel clause elaborates` |

## What is not possible

- Event routines are called by the program's own task. A deterministic body cannot use transput (`E-EFF-2`).
- There are no events for conditions of the operating system. A file that cannot be opened is the number that `open`
  yields, and a write that is refused is [`F-transput`](streams.md#when-the-output-cannot-be-written).

## How this is checked

- `tests/transput`: `event_mended`, `event_written`, `event_paths`, `event_view`, `event_given_other`, `event_places`,
  `format_restarts`, `format_given_restarts` and `format_end_left` have routines that change something.
  `fail_not_mended_*`, `fail_format_end_*`, `fail_format_restart*` and `fail_format_empty*` have those that do not.
- `tests/run`: `event_alive`, `event_loops` and `format_scope_alive` have the environs that live, `fail_event_*`,
  `fail_labels_*` and `fail_format_scope_*` those that have ended.
- `tests/run/fail_ended_*` have the places where a routine was set, `tests/sep/ended_set` those in a module compiled for
  linking, `tests/repl/ended_set_kept.in` one in an earlier input of a session.
- `tests/transput/fail_origin_*` has the places of failures.
