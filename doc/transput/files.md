# Files, books and positions

A file is linked with a book: pages of lines of characters, with a current position and a logical end behind the last
character.

## Choosing a channel

| Channel | Read | Written | `reset`, `set` | For |
|---|---|---|---|---|
| `stand_in_channel` | yes | no | no | reading a text from its start to its end |
| `stand_out_channel` | no | yes | no | writing a text from its start to its end |
| `stand_back_channel` | yes | yes | yes | a book that is written, read again and changed |

`create (f, channel)` makes a scratch book in memory that can do everything and lies in no file. `associate` makes a
book of a [row of characters](#rows-of-characters-as-a-book) or of a [string](#a-string-as-a-book).

`stand_back` is a scratch book that is there from the start; `write_bin` and `read_bin` use it.

### What `establish` and `open` do

| Channel | `establish` | `open` | `open` with the name `""` |
|---|---|---|---|
| `stand_in_channel` | yields 1 | reads the file | the standard input |
| `stand_out_channel` | makes the file, empty | makes the file, empty | the standard output |
| `stand_back_channel` | makes the file, empty | takes the book from the file | the book of `stand_back` |

### What the call yields

`establish`, `create` and `open` yield 0 where they succeed. Else the file is as it was, and the number says why:

| Number | Why |
|---|---|
| 1 | the channel establishes no books |
| 16 | the book is [in use](#one-book-several-files) |
| another | the system's error number, for example 2 where there is no such file |

```algol68 program
BEGIN
  FILE f;
  print ((whole (open (f, "no such file", stand_in_channel), 0), newline))
END
```
```output
2
```

## The four kinds of book

| Kind | Made by | Its text |
|---|---|---|
| output stream | the stand out channel, `stand_out` | goes to the file; only the line being written can be stepped back into |
| input stream | the stand in channel, `stand_in` | is fetched line by line, so a terminal or a pipe can answer |
| book in memory | `create`, a string, the stand back channel, `stand_back` | pages and lines that grow |
| book of fixed size | rows of characters | the rows themselves |

Streams have a chapter of their own: [Streams](streams.md).

## Moods

A file is in read mood, in write mood, or in neither.

| Behind | The mood is |
|---|---|
| `establish`, `create` | write |
| `open` on the stand in channel | read |
| `open` on the stand out channel | write |
| `open` on the stand back channel, `associate`, `stand_back` at the start | neither |
| `reset` | as behind `open` |
| `put`, `putf`, `put_bin` | write |
| `get`, `getf`, `get_bin` | read |

### The character and the binary mood

Beside that a file that can be transput in binary is in character mood, in binary mood, or in neither. The first is what
every other file is in.

| Behind | The mood is |
|---|---|
| `establish`, `create`, `open` | neither |
| `associate` | character |
| `put`, `putf`, `get`, `getf`, for every item | character |
| `put_bin`, `get_bin` | binary |
| `reset` | as at the start |

Without an item `put`, `putf`, `get` and `getf` set no mood at all, but `put_bin` and `get_bin` set theirs.

No transput is refused because of these moods: a stream can have characters behind values in binary. An event routine
that has turned one and nothing else has [changed nothing](events.md#what-does-not-count).

### Layout routines need a mood

`space`, `newline`, `newpage`, `set` and `set_char_number` read where the file is in read mood and write where it is in
write mood. In neither they fail with `F-transput`:

```algol68 fails F-transput
BEGIN
  FILE f;
  STRING text := "alpha";
  associate (f, text);
  newline (f)
END
```

So `get` or `put` something first.

## Positions

`char_number`, `line_number` and `page_number` tell the current position, counted from 1.

### `space` and `backspace`

`space` before the logical end moves over what stands there and leaves it. At the logical end a writer's `space` writes
a blank.

`backspace` at the start of a line fails (`F-transput`).

### `newline` and `newpage` when reading

- In the line of the logical end `newline` calls the routine for the logical end.
- On the last page `newpage` moves to the logical end and calls that routine too.
- A stream that is read has one page, so `newpage` reads it to its end.

### Places that `set` refuses

`set (f, page, line, character)` and `set_char_number (f, character)` take a place up to one behind the last. What they
do not take:

| Place | What happens |
|---|---|
| a number below 1 | `F-transput` |
| a line more than one behind the last of its page | `F-transput`, "set beyond its page" |
| a character more than one behind the last of its line | `F-transput`, "beyond its line" |
| behind the logical end | `set` moves to the logical end and calls the routine for it; without one, or where it yields `FALSE`, `F-transput`, "beyond the logical end" |

A file that is read takes the characters of the line as its bound. A file that is written takes what the line can hold.

## Pages, lines and their bounds

### The sizes of an established book

`establish (f, name, channel, p, l, c)` gives a book of `p` pages with `l` lines of `c` characters:

- behind character `c` the line has ended;
- behind line `l` the page has ended;
- behind page `p` stands the physical file end, and writing there fails unless a routine mends it.

A size of 0 or below is no bound. `create`, `open` and a string have none.

A book on the stand back channel keeps its sizes while the program runs: `open` gives them again. The file holds the
text alone, so another run does not know them.

### Earlier lines take no more characters

In a book in memory only the last line grows, the one with the logical end. An earlier line holds the characters it has.

What is put behind them goes to the next line; [under a format](formats.md#the-end-of-a-line) the line-end routine is
called. A number wider than the line fails.

### Lines longer than the bound

A named book may hold lines that are longer than its sizes allow, where its file was changed meanwhile. They are read as
far as the bound.

### Pages of a book in memory

- `newpage` on the last page ends it and begins another. On an earlier page it moves to the next.
- Where the last line holds no character the page ends with the line before it.
- At the end of an earlier page the page-end routine is called, and by default the next page follows.

In a text a newline ends a line and a form feed ends a page. So it is

- where the book comes from a string or a file;
- where a stream is written: `newpage` writes the form feed.

An input stream has one page. A form feed is a character of its line there, with the code 12.

## Rows of characters as a book

`associate (f, row)` takes the name of a row, of a page (`REF [] [] CHAR`) or of a whole book (`REF [] [] [] CHAR`).
Lower bounds are 1; another one fails.

- What is put stands in the row at once. What the program assigns to the row is what the file reads next.
- What is not written over stays.
- The logical end stands behind the last page, so everything can be read from the start.
- `space`, `newline` and `newpage` only move.
- Binary transput is not possible.

```algol68 program
BEGIN
  [1 : 12] CHAR row;
  FOR i TO 12 DO row[i] := "." OD;
  FILE f;
  associate (f, row);
  put (f, "alpha");
  print ((row, newline));
  row[1] := "A";
  reset (f);
  [1 : 5] CHAR word;
  get (f, word);
  print ((word, newline))
END
```
```output
alpha.......
Alpha
```

### What does not fit

| Beyond | Event | Without a routine |
|---|---|---|
| a line | line end | the next line |
| the last line of a page | page end | the next page |
| the last page, writing | physical file end | failure |
| the last page, reading | logical file end | failure |

A line-end routine that uses the row and resets the file makes the row a buffer of lines.

## A string as a book

`associate (f, s)` with a `REF STRING` is an addition of PA/68. The book has the string's text and grows as it is
written.

Behind a newline at the end of the text the book has one more line, which is empty.

The string receives the text up to the logical end at these moments:

- at every `newline` and `newpage` that is written;
- at `flush`, `close`, `lock` and `scratch`.

Between them it does not show what was put. A file that was only read leaves its string as it was.

Each of these copies the text. For a long text written line by line, rows of characters or `create` do without the
copies.

## The row or string must live as long as the file

The file keeps the name it is given. Where the name is newer in scope than the file, `associate` fails with `F-scope`: a
row of an inner block, or one that is generated in the call.

```algol68 fails F-scope
BEGIN
  FILE f;
  associate (f, LOC [1 : 80] CHAR)
END
```

The program's own name of the text keeps its scope, whatever the file does with it. Assigned to an older name it is
`F-scope`, as it would be without the file.

## Books on the stand back channel

A book on the stand back channel is in memory while a file is linked with it. At other times it lies in the file of its
name.

### What each routine does

| Routine | What it does with the file |
|---|---|
| `establish` | makes it, empty |
| `open` | reads it whole; the position is at the start |
| `close`, `lock` | writes the book to it, if anything was put |
| `flush` | writes it too, if anything was put, and the file stays open |
| `scratch` | writes nothing |

`open` also takes files that tell no size, such as those of `/proc` and pipes. A directory gives an empty book.

### An example

```algol68 program
BEGIN
  FILE f;
  IF establish (f, "notes.txt", stand_back_channel, 1, 10, 40) = 0 THEN
    put (f, ("alpha", newline, "beta", newline));
    set (f, 1, 2, 1);
    put (f, "BETA");
    reset (f);
    STRING first, second;
    get (f, (first, newline, second));
    close (f);
    print ((first, " ", second, newline))
  FI
END
```
```output
alpha BETA
```

### Files left open

Books of files that are still open are written when the particular program ends, also by a jump to `stop` or `fin`. With
`fin` that is behind the postludes, so what a postlude puts is in the file.

They are not written where the program fails, nor at the end of a session. `close` what must be kept.

## One book, several files

| The book is open | Another file |
|---|---|
| on the stand in channel alone | may open it on the stand in channel |
| on the stand out or the stand back channel | may not open it at all |
| on any channel | may not establish it, nor open it on the stand out or the stand back channel |

What is not possible yields 16. A file on the stand back channel counts as a writer from its opening on, also where it
only reads.

Books are told apart by their names as they are written: `notes.txt` and `./notes.txt` are two.

What was put into a stream that is never closed is in its file when the program has ended.

## Copies of a `FILE`

Behind `FILE g := f` both are linked with the same book:

| Shared | Each for itself |
|---|---|
| the book, the position, the moods, the format, whether it is open | the event routines, the string terminator |

So `reset (f)` resets `g` too and `close (g)` closes `f`, but `make_term (g, ",")` leaves `f` as it was.

Closing a copy of `stand_in` or `stand_out` ends the copy alone, and the program's input and output go on. Closing a
copy of `stand_back` closes its book.

## Where a string that is read ends

`get` into a `STRING` reads up to the end of the line or to a character of the terminator that `make_term` gave. That
character stays unread.

The file is asked at every character. So a line-end routine may give another terminator, and the string goes on in the
next line up to the new one.

## Conversion keys

A file has a conversion key (RR 10.3.1.3.dd), the table by which characters are converted when they are written and
read. Opening gives a file its channel's key.

`standconv (channel)` yields that key, and `make_conv` gives it to a file: `make_conv (f, standconv (chan (f)))`.

There is one key, the one every channel has. Under it a character is itself, and a text outside is UTF-8. No character
is without a conversion.

Giving a file its key again changes nothing. Any other key fails with `F-transput`, and so does `make_conv` for a file
that is not open.

The modes of a key and its book have no names. Their selectors
[belong to the implementation](../libraries.md#names-that-belong-to-the-implementation).

## How this is checked

- `tests/transput`: `moods`, `char_moods`, `pages`, `establish_pages`, `named_book_bounds`, `compressed_lines`,
  `associate`, `books`, `conversion_key` and the failing programs beside them.
- `tests/run`: `backbook`, `file_copies`, `files_shared`, `fail_associated_scope`. Sessions are `tests/repl/backbook.in` and
  `tests/repl/associated_scope.in`.
