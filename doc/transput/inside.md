# Inside transput

How files, events and streams are made, for whoever changes them. Formats have their own chapter:
[Inside formats](pictures.md).

## One text for every engine

Transput is PA/68 text of the standard prelude:

| File | What it has |
|---|---|
| `rt/prelude/transput.a68` | books, channels, files, layout, transput without a format |
| `rt/prelude/formats.a68` | formats |
| `rt/prelude/binary.a68` | binary transput |
| `rt/prelude/ga68compat.a68` | the names of GNU Algol 68's prelude |

`rt/prelude/gen_standard.py` puts the first three into `rt/prelude/standard.a68`. The reference interpreter interprets
that text, and the compiled engines compile it with every program, without the routines the program does not need.

### What the engines provide

Holes, and nothing else:

| For | Holes |
|---|---|
| descriptors | `fopen`, `fcreate`, `fclose`, `fputs`, `fputc`, `fgets`, `fflush`, `fback`, `fforward`, `fsize` |
| what the system refused | `errno`, `strerror` |
| the value of a real that is read | `text to real` |
| the hidden modes | the handles of `FILE` and `CHANNEL`, the three fields of `FORMAT` |
| what a file keeps | `kept by`, `primal name`, `primal routine` |
| event routines | `event base`, `event storage`, `event alive`, `same routine`, `kept call`, `kept done` |
| failures | `transput error` (the Report's `undefined`), `scope error`, `event not mended` |
| the place that a failure names | `transput origin` and the two that set it |

An engine cannot judge a change of this text by itself, since all engines run the same one. The build before the change
can, and Algol 68 Genie.

## Files, views and records

The Report's `FILE` is a structure. Its book, position, moods and format are names; its terminator, conversion key and
event routines are plain values (RR 10.3.1.3.a). A copy shares the names and keeps the values.

| Mode | What it holds |
|---|---|
| `FILE` | the handle of a view |
| `Pa68View` | the record, the terminator, the seven event routines and their witnesses |
| `Pa68File` | the record: book, position, moods, what is possible, counts of what was transput, how far the format is nested |
| `Pa68Formatting` | a record beside it: the states of the format and the [pictures taken ahead](pictures.md) |

- Opening gives the `FILE` a view with the defaults, also `open (f, "", stand_in_channel)`, which shares the standard
  input's record.
- A routine that changes a value gives the `FILE` a copy of its view at every call. Whether another `FILE` holds the
  view cannot be told.
- An event reads the view where it happens.
- Views and records are never given back. A loop that sets event routines makes a view at each turn.

### A record stays where it is

`pa68_files` is a table of names of records. A record never moves, because routines of the program run while a transput
routine works with it. Whatever is kept over such a call is reached through a name that stays.

### Positions

`cpos` and `lpos` are the Report's current position and logical end, values of `Pa68Pos`, compared by `BEYOND`, page
first.

- The logical file has ended when `lpos` is not beyond `cpos`.
- Writing moves `lpos` when `cpos` gets beyond it.
- `set` to a place beyond `lpos` moves to `lpos` and calls the routine for the logical end.

### Lines in memory

- A line is a row that grows by doubling. `used` holds how many characters count, so `UPB` of the row says nothing.
- `page_first` has the first line of every page.
- A stream that is read holds one line, the last it fetched, because it never goes back.

### Room and length

`pa68_line_room` is what a writer may fill, `pa68_line_length` what a reader may take (RR 10.3.1.6.aa, c, d). The line
of the logical end has the book's bound as its room, every other line of a book in memory its characters.

`set` asks for the bounds of a place in a routine of its own, and only where they can matter. In place it would make the
frame of `set` larger.

### Books left open

The lowering calls `pa68_books_left` where the particular program ends or stops, but only where its text applies
`stand_back_channel` or `chan`. No other program can have such a file. `pa68_fin` calls it behind the postludes.

## The record is handed on

A routine of the transput looks its file's record up once, where it is entered, and hands it on: `put` to
`pa68_put_item_of`, `pa68_next_pos_of`, `pa68_put_char_of`.

Behind every call of the program's code the record is looked up again: that code may have closed the file or opened
another book. The moods are set again too, as the Report sets them before every item.

### Where the program's code runs

- routines in the list of `put` or `get`;
- event routines, also those that `space`, `newline` and `check pos` call;
- the routines for value errors and character errors;
- replicators, widths and format patterns; a general pattern's `put` or `get`.

A routine that may make such a call takes the caller's `REF REF Pa68File` and leaves the current record in it.

`tests/tools/lookups-check.py` reads from the native text how often each routine looks a record up.

## What a value written costs

The Report writes a text character by character. The prelude writes runs:

- `pa68_room` says how many characters the line takes from here without anything to ask. That many are written at once.
- Where it says none, one character is asked for by itself, with the event routines, as in the Report.

A call leaves behind the row of its values, and for a number its text and digits. A value under a picture leaves no
more: [Pictures that stay](pictures.md#pictures-that-stay). `tests/tools/putcost-check.py` bounds the time and the
storage.

### Messages

A message put together from texts is made in a routine that does nothing else and fails (`pa68_unwritten`). The
optimiser does not copy such a routine into those that write, so their frames stay small.

## What a value read costs

Reading takes runs too. `pa68_ahead` says how many characters of the line can be taken without a question: digits, or a
string up to a terminator, which stays unread.

The characters of the value stand in one row of the routine, which doubles when it is full.

- One character is tested by `peek_one`, a set of them by `peek`.
- A line that a stream fetches leaves its characters behind once more, those of the hole's text.
- A value under a picture is read into a row that has a place for each character the frames can take.
- `tests/tools/getcost-check.py` bounds what reading leaves behind.

## What a conversion costs

Conversions work on natural numbers of any size, in rows that are local storage:
[Conversions](../floating/inside.md#conversions).

- Digits behind the point are made only as far as they are asked for. All digits before the point are made, and the
  zeros before the first digit that `float` wants.
- `fixed` and `float` write their text once, into a row of its length.
- A text is converted by what its digits say. An exponent that alone decides is answered at once.
- An integer that both hosts' `INT` can hold is divided as an `INT`, because a division of a `LONG INT` is a call in C.

`tests/tools/realcost-check.py` bounds time and storage. A result does not show a conversion that makes far too many
digits.

## Events

### `check pos` and `next pos`

Both follow the Report (RR 10.3.3.2.c, 10.3.1.6.dd):

- `check pos` asks for a good page first. Then it calls the line-end routine as long as it yields `TRUE` and the line
  has still ended.
- It makes no newline. `next pos` does.

A format reads a character by `pa68_read_char_of`: `check pos`, then `get char`. Between them it calls the routine for
the logical end where the position stands behind a last line without a newline (`pa68_open_end`).

The default line-end routine is not called by `check pos`: it would yield `FALSE` and change nothing. A line-end routine
of the program is marked in the view (`line_own`).

### The state of a file

`pa68_shot` takes the state before an event routine is called, and `pa68_unchanged` compares it where the condition is
asked again:

- the view, by what it holds and not by which it is;
- `cpos` and `lpos`;
- `puts`, a count of the characters and runs that were written;
- how many formats the file has been given, and the place reached in the present one (`pa68_place`).

No mood is in it: an event routine that has only turned one has changed nothing. A picture that a flush took ahead counts as not
reached.

Whether two routines are the same is asked of the engine (`same routine`): the same text over the same frame.

### Ends of a stream

The end of a stream that is read is no function of this state. So the descriptor is asked again before the comparison.
Where it has more, a line has been fetched and `lpos` has moved.

### Witnesses

A setter takes a witness of the environ the routine needs: the age of its frame, and that of the innermost bracket that
holds its storage.

The call asks whether it lives (`event alive`). A format has a witness for each of its routines.

| Engine | How it answers |
|---|---|
| interpreter | looks for an activation with that frame, in the running task, those above it and the live constituents |
| compiled | keeps a registry of the stack frames that routines were set over |

The bytes of a frame are no answer. The calls behind a routine that has returned may lie over its place and leave the
old age there.

### The registry of frames

It is in `rt/c/pa68par.c`, a row for each stack, ordered by place, with one entry a frame.

- The witness enters the frame.
- The entry goes where the routine returns, where a jump arrives above it, and with the stack of a fiber that ends.
- An entry is found by halving after a look at the last one.

The frames of the program and of modules are static storage. For them only the bracket is asked. Routines of primal
scope, and those over a frozen environment, are always called.

`tests/native/watch_order_test.c` holds the registry against a model, and `tests/tools/watchcost-check.py` bounds its
cost.

### Environs without storage

A clause of labels, the control of a loop and the identifier of a conformity alternative are environs too. Where a
routine text or a format's unit needs one, the lowering gives it two entries in the frame, without storage.

The witness names them. Other loops and alternatives get none: `tests/ir/kept_environs.a68`.

### The revocation

At `fin`, or at a stop that revokes, `pa68_fin` tells the engine which frames the modules not yet revoked have
(`revoking`, `revoked`). A witness over another environ of the program then says that it has ended.

### Where a failure is told

The origin of the transput is a word of the fiber that runs. The lowering sets it around these calls, outside the
standard environment:

- every call of a routine whose mode reaches `FILE`, `CHANNEL` or `FORMAT`, but for a routine that the program declares
  with a text;
- every formula of an operator with such a mode.

A label that a jump out of such a call can reach sets it back. Calls inside the prelude set nothing, so the origin of
`print`'s `put` is the call of `print`.

#### Where a routine was set

A witness also keeps the origin of its setter. The prelude brackets every call of a kept routine (`kept call`,
`kept done`), so a jump that fails there can name where the routine was set.

Where the environ has ended the prelude writes `kept call` too, and then `scope error` in the place of the call. That
failure names the setter of the call begun last.

## Output streams

The compiled engines hold lines in the system layer (`rt/sys/src/lib.rs`), for each descriptor that is written:

| What | Until |
|---|---|
| the unfinished line | the events of [When a line is out](streams.md#when-a-line-is-out) |
| the finished lines | those of [When the lines are written](streams.md#when-the-lines-are-written), or a full block |

- Every entry of the layer that touches a file asks which lines it must write out first, by the file's device and inode.
- `space` before the logical end steps forward in the line that is held (`fforward`). Where that line is out already,
  the position moves on alone.
- A new way for a program to wait writes the finished lines out before.
- A new way out of a program goes through the layer's exit.

### The lock

The lines of all descriptors lie under one lock (`lines`). A worker that is about to call a C function takes it too, and
writes out what the program has printed.

### The lock at an end

An end of the program takes the lock with `lines_at_end`:

- It waits for as long as another thread is in the system's write (`WRITER`), as a program with one thread does.
- It never waits for its own thread (`HOLDS`), nor for the write of a thread that the child of a `fork` does not have.
- A thread that has the lock and is in no write is through at once. Where it hangs, the end goes on after a while.
- A `fork` or a signal may come while the lock is held without a write: then the end goes on after a while, too.

A new way out of a program uses it, because "held" is not "nothing to do".

### Which end decides

While an end waits another one may come. The first claims (`claim`).

- A later end sleeps until the process is gone, but no longer than a while behind the last write: it may hold a lock that
  the first one needs.
- It does not sleep where its thread has the lines: the first end waits for that.
- The handler of the C library's `exit` claims where nobody has. It sleeps for a signal handler's end alone: every other
  leaves through the same `exit`.
- Refused storage claims, and goes to the `exit` at once: nothing is allocated on its way.
- Whoever takes the lines gives way to a waiting end (`ENDS`), a failure's message too.

### Refusals

The prelude looks at the answer of every write. Where held text is refused on another occasion, that is noted with the
descriptor's line and told at its next write, its close, or the end of the run.

The signal for a file that may not grow is held back around the layer's writes.

### The interpreter's output

The reference interpreter keeps the same lines and writes them at the same events (`src/engine/interp.a68`). It asks
which file a descriptor is, and whether it is a terminal, through the module `HOSTTEXT`.

## Input streams

The system layer has a reader for each descriptor (`pa68_sys_get`). It asks the system once each time it needs more
bytes, and keeps what the program has not taken.

- Descriptors that cannot be positioned share one reader for each file.
- An answer never has more characters than asked for, nor more bytes than there is room.
- What the reader holds ahead is given up at the next read where the program has written into just these bytes, or has
  made the file anew. A write elsewhere in the file leaves it.
- A pipe's bytes are never given up.

`tests/native/reader_test.c` drives the reader alone.

### Reads that wait

A read that may wait is a wait of the runtime. A second constituent that reads the same descriptor meanwhile waits for
the first in a wait of its own.

### The interpreter's input

The interpreter's descriptors are its host's. So places, sizes, links and the number of open files are the system's, as
in a compiled program. In the bootstrap stage a pipe is read a byte at a time.

## What a list is taken apart into

Straightening is a coercion to a row of a transput union (`straighten` in the coercer, `splice` for an element of a
display). `BYTES` is straightened too and never widened first.

The C backend writes a helper for each mode and union that counts and fills. The count, which comes first, fails at a name
that is `NIL`. The natively compiled engines do the same through mode descriptors (`pa_straighten_count_d`).

## What holds it

| What | Tests |
|---|---|
| views and copies | `tests/run/file_copies.a68` |
| records that stay, looked up again | `tests/transput/files_within.a68`, `tests/run/transput_refile.a68`, `transput_get_refile.a68`, `transput_getf_refile.a68` |
| runs, across the ends of lines and pages | `tests/transput/runs.a68`, `get_runs.a68` |
| bounds of lines and pages | `tests/transput/compressed_lines.a68`, `line_room.a68`, `newpage_read_in.a68` |
| a stream asked again at its end | `tests/tools/mended-check.py` |
| when lines are written, from outside | `tests/tools/writes-check.py`, `pipes-check.py` |
| the end of a program beside a thread that writes | `tests/native/ends_test.c`, `tests/tools/ends-check.py` |
| the texts of numbers | `tests/tools/realwrite-check.py`, `realread-check.py` |
