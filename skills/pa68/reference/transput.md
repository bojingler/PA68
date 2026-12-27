# Transput: files, books, formats and numbers as text

PA/68 has the Report's transput (RR 10.3) as PA/68 text of the standard prelude, one implementation for every
engine: `print`, `read`, `put`, `get`, `printf`, `readf`, `putf`, `getf`, binary `put_bin` and `get_bin`, files,
channels, books, event routines and formats. `doc/transput.md` describes it, with what PA/68 adds and what is not
built. The standard environment's names are written with underscores: `stand_out`, `on_line_end`,
`char_number`, `set_char_number`, `put_bin`.

## Files and channels

- Choose the channel by what the file must do (RR 10.3.1.2): `stand_in_channel` to read a text,
  `stand_out_channel` to write one in sequence, `stand_back_channel` for a book that is written and read, reset and
  set: `establish (f, name, stand_back_channel, pages, lines, characters); put (f, ...); reset (f); get (f, ...);
  close (f)`.
- `establish` makes a new book (an empty file), `open` takes an existing one; both yield an integer that is not 0
  where they fail: test it before using the file. A book that is open cannot be opened for writing or established
  again (the call yields 16).
- `close` (or `lock`) is what keeps a book; `scratch` throws it away. Do not rely on the end of the program to keep
  what an open file holds, and never on a failing one.
- A number written with `put` and read back with `get` is the same number only where enough digits were written;
  compare with a tolerance, or write and read binary (`put_bin`, `get_bin`) where the value must come back.
  Establish a file for binary values without bounds (0, 0, 0): the end of a bounded line is a character in the file.
- A complex number of any size is written and read with its mark (`+1.5e +0 I-2.5e +0`): two reals without an `I` or an
  `i` between them are a character error where a complex number is read, also into a structure of two reals `re`, `im`.
- A `FILE` copied by an assignation (`FILE g := f`) shares the book, the position and the moods with `f`, and has
  event routines and a string terminator of its own (RR 10.3.1.3).
- A text outside is UTF-8, and a character is written and read as itself: the one conversion key there is, which every
  channel has. `make_conv (f, standconv (chan (f)))` is taken and changes nothing.
- A write the system refuses (a full device) is the failure `F-transput` with the system's text, status 1, at the
  write or, for what the runtime held back, at the end of the run.

```algol68 program
BEGIN
  FILE f;
  IF establish (f, "notes.txt", stand_back_channel, 1, 10, 40) /= 0 THEN
    print (("cannot establish notes.txt", newline))
  ELSE
    put (f, ("alpha ", whole (42, 0), newline, "beta", newline));
    reset (f);
    STRING first, second;
    get (f, (first, newline, second));
    close (f);
    print ((first, "|", second, newline))
  FI
END
```
```output
alpha 42|beta
```

```algol68 program
BEGIN
  REAL third = 1.0 / 3.0;
  FILE f;
  IF establish (f, "values.bin", stand_back_channel, 1, 10, 80) = 0 THEN
    put (f, third);
    put_bin (f, third);
    reset (f);
    REAL as_text, as_bits;
    get (f, as_text);
    get_bin (f, as_bits);
    close (f);
    print ((as_text = third, " ", as_bits = third, newline))
  FI
END
```
```output
F T
```

## A row or a string as a book

- A row of characters is a book of fixed size: `[1 : 80] CHAR line; FILE f; associate (f, line)` (a page is
  `[1 : n] [1 : m] CHAR`, a book three rows deep; lower bounds 1). What is put stands in the row at once; what the
  program assigns to the row is what the file reads after `reset (f)`. What does not fit is an event: the line end,
  page end and physical file end. A routine given to `on_line_end` that uses the row and resets the file turns the
  row into a buffer of lines.
- A `STRING` variable is a book that grows (PA/68's own, beside the Report's rows): its text is read from the
  string, and the string receives what was written at every `newline` and `newpage` and at `close`.
- A book in memory (a string, `create`, a named book) grows in its last line only: a line that a newline has
  ended keeps the characters it has, and what is put behind them goes to the next line (under a format the
  line-end routine is called). Set the position into such a line to write over what stands there.
- `put (f, n)` of an integer needs `int_width + 1` characters on the line: into a short row write `whole (n, w)`.
- The file keeps the name it is associated with, so the rows or the string live at least as long as the file:
  declare them in the file's range or outside it, never in an inner block, and never generate them in the call.

```algol68 program
BEGIN
  STRING text := "";
  FILE f;
  associate (f, text);
  FOR i TO 3 DO put (f, (" ", whole (i * i, 0))) OD;
  newline (f);
  close (f);
  print ((text));
  [1 : 12] CHAR row;
  FILE g;
  associate (g, row);
  put (g, ("in a row", " "));
  print ((row[1 : 8], newline))
END
```
```output
 1 4 9
in a row
```

```algol68 fails F-scope
BEGIN
  FILE f;
  associate (f, LOC [1 : 80] CHAR);
  put (f, "lost")
END
```

## Event routines

The installers are the Report's: `on_logical_file_end`, `on_physical_file_end`, `on_page_end`, `on_line_end`,
`on_format_end`, `on_value_error`, `on_char_error`. A routine yields `TRUE` where it has mended the situation.

- An event routine set on a file stays set: one that mends a line end is also called when the file is read back.
  Set another before.
- An event routine may be set over any environ; where the file calls it after its environ has ended, the program fails
  there (`F-scope`), and the message names the call that set the routine. A loop is such an environ for a routine that applies its control (one environ for all turns), and
  an alternative of a conformity clause for one that applies the specification's identifier: set the routine again
  behind the loop or the clause, or hold what it needs in a variable of the range around. A routine that jumps to a
  label of the program's own range, as the reading loop of `SKILL.md` does, is always alive. A clause that declares
  nothing but has labels is an environ of its own too: a routine that jumps to one of its labels fails where it is
  called once the clause has ended, and also where the clause runs again (each elaboration is another environ); set the
  routine again in each. A format a file keeps is judged the same way where the file calls one of its routines (a
  replicator, a general pattern's parameter).
- Event routines run in the program's own task: a deterministic body does no transput at all.
- A routine that yields `TRUE` having changed nothing of the file (where the Report would call it again for ever;
  reading, or moving the position and taking it back, changes nothing), and a format-end routine that yields `TRUE` and
  gives the file no other format, fails with `F-event-not-mended`; so does a format that begins again (the routine
  yields `FALSE`, or there is none) and ends again while the same value waits, with nothing of the file changed
  (`printf (($ 0 (d) $, 7))`, `printf (($ $, 7))`). The failure stands at the program's call of the transput during
  which the event arose (the call of `print`, not the `put` inside it), naming the page, line and character of the file.

```algol68 fails F-scope
BEGIN
  FILE f;
  [1 : 1] [1 : 4] CHAR page;
  associate (f, page);
  PROC arm = VOID:
    BEGIN
      INT lines := 0;
      on_line_end (f, (REF FILE g) BOOL: BEGIN lines +:= 1; FALSE END)
    END;
  arm;
  put (f, "too long for the line")
END
```

## Formats

PA/68 checks the text of a format when it compiles the program (`E-SYN-46` to `E-SYN-50`; `doc/transput/formats.md`,
"The text of a format is checked"). The rules of RR 10.3.4 that programs get wrong:

- One pattern a picture, and a comma between pictures: `$ 3d x, b x, 2a l $`. Written without the commas it is one
  picture with the frames of three patterns.
- A sign mould is zero frames and a sign frame (`3z+`, `zz-`), digit frames follow it; a `d` before the sign ends
  the pattern. Sign, boolean and radix frames and the zero frames of a sign mould take no `s`; sign, point,
  exponent, complex and boolean frames take no replicator. A radix is 2, 4, 8 or 16.
- A frame is insertion, replicator, suppression, marker (`3sd`, not `s3d`). An insertion is literals and
  alignments (`"x=" 2x`, `l`, `p`, `3q`, `10k`, `y`).
- A literal behind a literal needs a replicator between: `"ab" 1"cd"`; two quotes side by side are a quote inside
  one literal. The alternatives of a choice pattern are literals: `c ("a", "b")`.
- A collection is insertion, replicator, a list of pictures in parentheses, insertion, and a comma before the next
  picture: `"<" 2 (d, x) ">", d`.
- A real pattern has a point or an exponent frame; the parts of a complex pattern are real patterns.
- A real picture without a sign frame cannot hold a negative number, and an exponent frame without one no negative
  exponent: both are value errors (`on_value_error`), as is an exponent with more digits than its frame.
- A zero frame behind a digit frame suppresses again: `zd"-"zd"-19"2d` writes ` 1-1-1968` for 1, 1 and 68.
- `g` has one to three widths, each a unit, with commas between them. A clause that declares or a brief choice is one
  width where it stands alone (`$ g (INT a = 1, b = 5; a + b) $`) and has its own parentheses beside another
  (`$ g ((b | 5 | 6), 2) $`).
- A dynamic replicator (`n (k + 1)`) is called when its picture or collection is staticized, before its insertions
  are performed: output written inside its clause comes first. A format text whose replicators are dynamic has the
  scope of what they apply: a routine cannot yield one made of its own parameters. Write the picture where it is
  used.
- A format given to a file replaces the one it had, also when a routine does it in the middle of a call (a page head
  written with `putf` in `on_page_end`): write such a head with `put` and `whole`, or give the file its format again
  behind it.
- A format makes no newline where a line ends: the line-end routine is called, and where it (the default, or yours)
  leaves the line ended, the next character fails (`F-transput`, "writing beyond the end of the line"; a character
  read there likewise; behind a stream's last line without a newline the routine for the logical end is called
  first). Put an `l` where a line is to end, or give the file a line-end routine that makes a newline.
  `put`, `get` and the general pattern `g` make one by default. The standard output and a string as a book have no
  bound on the line being written; a book from `establish` with a number of characters and rows of characters have
  one.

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

```algol68 refused E-SYN-46
BEGIN printf (($ 3d x b x 2a l $, 7, TRUE, "ab")) END
```

```algol68 fails F-transput
BEGIN
  [1 : 1] [1 : 2] [1 : 8] CHAR page;
  FILE f;
  associate (f, page);
  putf (f, ($ "eight ch" l "a line too long" $))
END
```

## Numbers as text

- `whole (i, w)`, `fixed (x, w, d)`, `float (x, w, d, e)`: a width of 0 writes the shortest text, a negative width
  writes a sign only where the number is negative. `fixed (0.5, 0, 2)` is `.50`, no zero before the point.
- Never find the digits of a real by arithmetic on it (multiplying by ten until it has the wanted digits): every step
  rounds, and an infinity never leaves the loop. Take the text of `fixed`, `float` or `whole`, which PA/68 makes from
  the exact value, and lay that out.
- A real needs 17 significant digits to come back as the same `REAL` (binary64), 9 as a `SHORT REAL`, 21 as a
  `LONG REAL`: the picture `$ +d.16d e+3d $` writes them for a `REAL`. `float` needs a width (`float (x, 0, d, e)`
  is all stars).
- A text read as a number is converted exactly (correctly rounded). An exponent or a count read from a text is not
  accumulated without a bound: decide from it before any work that grows with it.

```algol68 program
BEGIN
  REAL x = 0.1 + 0.2;
  print ((fixed (x, 0, 2), " ", x = 0.3, newline));
  printf (($ +d.16d e+3d l $, x))
END
```
```output
.30 F
+3.0000000000000004e-001
```

## Positions in a line of output

- A transput list is a row display, elaborated before the routine is called: in
  `print (("x = ", char_number (stand_out)))` the position is taken before `x = ` is written. Ask for a position in a
  statement of its own.
- `backspace` and `set_char_number` move in the line that is being written; what is put next takes the place of what
  stands there. On a stream (the standard output, a file written in sequence) only the unfinished line can be stepped
  back into: once it has been shown (a prompt before a read, `flush`, `close`) it is gone, and what is put over it
  fails. Compose a line, then end it. A format's `k` and `y` are the same two moves. `space` (and `set_char_number`
  forward, a format's `x`) moves over what stands in the line and writes nothing; it writes a blank only where nothing
  has been written yet.
- A compiled program writes finished lines into a file or a pipe in blocks, on a terminal as they end; a line it
  wrote is there before it reads anything, calls a C function or writes to the standard error. A peer that reads
  the program's output line by line sets `PA68_OUT_LINES=1`; a program need not care. Where it wants a line seen
  at a moment of its own (a progress line without its newline), `flush (stand_out)`, an extension of PA/68, writes
  out what the file holds, the unfinished line too, which then cannot be stepped back into.

```algol68 program
BEGIN
  print (("total: ......"));
  set_char_number (stand_out, 8);
  print ((whole (42, 0), newline))
END
```
```output
total: 42....
```

## The POSIX layer of the GNU prelude

The GNU compatibility prelude (`rt/prelude/ga68compat.a68`, given after the standard one) has the descriptors of
POSIX: `fopen (path, file_o_rdonly)`, `fcreate (path, mode)`, `fgets (fd, n)` (n characters, or a line with its
newline where n is 0), `fputs`, `fclose`, `fsize`, `lseek`, `errno`, `strerror`, beside `argc`, `argv`, `getenv` and `posix_exit`
(`SKILL.md`). There `fopen` opens a file that is there as its flags say, which have GNU Algol 68's values and meaning:
`file_o_rdonly` (0), `file_o_wronly` (written from its start, not made empty; with `file_o_rdonly` the same),
`file_o_rdwr` (one place for reading and writing), `file_o_default` (what the permissions allow: both, else reading,
else writing; with `file_o_trunc` still `file_o_default`), `file_o_trunc` makes the file empty (also with
`file_o_rdonly` alone); `file_o_rdwr OR file_o_wronly` neither reads nor writes. A new file is made by `fcreate`. A pipe
or a named pipe is read as it comes: a line is there when its newline is. Bytes that are no UTF-8 are read as U+FFFD,
one for each ill-formed sequence, the well-formed bytes behind it kept.

A file's size is not its length: a pipe, a named pipe, `/dev/stdin` as a pipe and the files of `/proc` tell 0 and
have bytes. Read by the size where it is above 0, else in pieces until a piece is empty.

The GNU prelude also has GNU Algol 68's `string_to_real (s, r)` (and `string_to_long_real`,
`string_to_long_long_real`; there is no `string_to_int`): the Report's `string to L real`, which yields whether `r`
was given the value. `s[1]` is the sign, `"+"` or anything else for minus; the digits follow, `^` is the times-ten
character and the exponent behind it begins with its own sign. A digit is `0` to `9`, `a` to `f` (ten to fifteen) or a
blank (zero); any other character makes the text no number. The value is correctly rounded, as `get` reads it.

```algol68 program convert.a68 gnu
BEGIN
  REAL r := 0.0;
  IF string_to_real ("+1.5^+2", r) THEN print ((fixed (r, 0, 1), new_line)) FI;
  BOOL signed = string_to_real ("1.5", r);
  print ((signed, " ", fixed (r, 0, 1), new_line));
  BOOL lettered = string_to_real ("+1.5e2", r), crossed = string_to_real ("+1.5x", r);
  print ((lettered, " ", crossed, " ", fixed (r, 0, 3), new_line))
END
```
```output
150.0
T -.5
T F 1.642
```
