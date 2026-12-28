# Streams: when output is written, and what a read finds

A program does not have to care when its lines leave it, unless another process waits for them, or the device is full.

## The line of an output stream

An output stream can step back in the line that is being written:

```algol68 program
BEGIN
  print ("total: ......");
  set_char_number (stand_out, 8);
  print ((whole (42, 0), newline))
END
```
```output
total: 42....
```

- `backspace` steps back, and `set_char_number` goes both ways. What is put next takes the place of what stands there.
- `space` moves on over what stands there; at the end of the line it writes a blank.
- `newline` and `newpage` end the whole line, also what stands behind the position.
- A character 10 or 12 ends the line where it is put behind the last character. Before that it takes the place of a
  character, as any other does.

### When a line is out

A line that has been written out unfinished cannot be stepped back into: `backspace` then fails with `F-transput`. That
happens

- when its file is closed or flushed, and when the program ends or fails;
- when the same file is read, sized or positioned, through whatever descriptor;
- when the line is longer than 64 KiB, counted in bytes of UTF-8. What follows can be stepped back into again.

For the standard output it also happens before the standard input is read, so a prompt is seen, before anything goes to
the standard error, and after an input of a session.

### In a session

Behind an input the standard output stands at the end of its line, wherever the input had left it.

The unfinished line of another file stays: the next input can step back in it.

### Writing over what is out

The program may have stepped back before the line went out. Then what is put next would take the place of characters that
are gone, and it fails with `F-transput`:

```text
writing over what has been written out
```

`space` or `set_char_number` to the end of the line, `newline` and `newpage` go on from there.

### The standard error

It has no line of its own: every write goes out at once. It has no `FILE`; the GNU layer's `fputs (stderr, text)` writes
to it.

## When the lines are written

On a terminal every line is written when it ends. Into a file or a pipe a compiled program writes its finished lines in
blocks of 64 KiB. The program itself cannot tell.

### When a block goes out early

What is held back is written

- before it reads, sizes or positions the same file, writes to it through another descriptor, or opens a file by name;
- before anything goes to the standard error;
- before it may wait: before every read, before a write to another descriptor, before a call of a C function, and before
  it waits for the C functions that constituents of a parallel clause are in;
- when the file is closed, and when the program ends or fails.

So a program never waits while it holds a finished line that somebody else is waiting for.

### What others see

What changes is when another process sees the lines. A program that is killed loses what it holds, up to 64 KiB.

### At the end of the program

The end waits until the lines are out, also where another thread is writing them. That may be a worker with a future that
nobody awaits: it writes them before it calls a C function.

So a slow reader delays the end, and nothing is lost. A reader that has stopped keeps the program, as it does without a
worker: a stopped process, a halted terminal, a full pipe that only the program itself reads.

### When two ends meet

Of two ends the first decides the status, also while it waits. A failure counts as an end once its message is out.

An `exit` that a C function calls in another thread decides even as the second, because the C library lets one thread
through its `exit`.

### Every line at once

`PA68_OUT_LINES=1` in the environment makes a program write every line when it ends, whatever the output is.

The interpreter of the bootstrap stage always does. The installed one is a compiled program and holds lines like any
other.

### `flush`

`flush (f)` is an addition of PA/68. It writes out what the program has written to `f`, and `f` stays open with its
position and moods.

| `f` is | What happens |
|---|---|
| an output stream | the lines that are held and the unfinished one are written |
| a string as a book | the string receives the text, the unfinished line too |
| a book on the stand back channel | the book is written to its file if anything was put, and again when it is closed |
| read, or a row of characters | nothing |

A write that is refused fails at the `flush`.

## When the output cannot be written

A write that the system refuses is `F-transput` with the system's text, status 1:

```text
pa68: error F-transput: the standard output cannot be written: No space left on device
```

For another file the message has its name or its descriptor:

```text
pa68: error F-transput: the file of descriptor 3 cannot be written: No space left on device
```

A [book on the stand back channel](files.md#books-on-the-stand-back-channel) whose file cannot be opened for writing has
a message without either: `the book cannot be written to its file`.

Where a limit is set on the size of files, the text is `File too large`, and no signal ends the program.

### Where it is told

| What was refused | Where the failure is |
|---|---|
| a write | at that call; what is held back is told when its block is full |
| a book on the stand back channel, or a stream that is closed | at `close` |
| lines written on another occasion, such as before a read | at the next write to that descriptor |
| what is left at the end | behind the program, as in the line above |

- A program that has failed keeps its own failure and status.
- A refusal is told once. Where `fputs` or `fclose` of the GNU layer has answered with it, the end of the program says
  nothing more.
- `puts` answers nothing, so its refusals are told at the end.
- Where several files are refused at the end, one is told, the one with the least descriptor.
- Between two inputs of a session nothing is told. A session tells what is left at its end, with status 1.

What the tools of PA/68 say is in [When a file cannot be written](../options.md#when-a-file-cannot-be-written).

## When a file is read

A read takes what the file has at that moment. A line from a pipe is there when its newline is, and a file of any size
is read in little storage.

### Files that the program writes too

- What the program has written is in the file before it reads that file again, also through another descriptor.
- A read behind that finds the file as it is then, also where the program has made the file anew.
- What a C function or another process writes is seen at the next block, as with C's own reading.

### A last line without a newline

A stream takes it for a line like any other:

- `get` reads it to its end, and `newline` goes behind it. The next read calls the routine for the logical end.
- A format makes no newline. Where it asks for a character behind that line, it calls the routine for the logical end
  there. A line-end routine of the program comes first and may mend the end of the line.

In a book in memory the logical end stands in such a line, behind its last character (RR 10.3.1.5.i). There a `STRING`
that is read to the end calls the routine for the logical end, and so does a `newline`.

### Two descriptors of one pipe

Descriptors of one pipe, named pipe or terminal share what has been read ahead. So the standard input can be read by
turns through descriptor 0 and through `/dev/stdin`. A read of `/dev/stdin` writes a prompt out first.

### Reads that wait

In a compiled program a read that waits, or the opening of a named pipe, does not hold the others: another constituent
of a parallel clause runs meanwhile, and a collection does not wait for it.

The interpreter's reads hold the other constituents.

### Writes that wait

A write waits where a pipe is full. It holds the program's thread and with it every constituent of a parallel clause,
on every engine.

So a constituent must not write more into a pipe than it holds where only another constituent reads that pipe: the
program would stand still. How much a pipe holds is the system's affair, and it may be two pages.

### Bytes that are no UTF-8

Each ill-formed sequence is read as one character, U+FFFD. The well-formed bytes behind it are kept. This is the Unicode
Standard's substitution of maximal subparts, and all ways of reading follow it, the library's `ENCODINGS` too.

## Files of the GNU layer

With `--gnu` a program has the descriptors of POSIX: `fopen`, `fcreate`, `fclose`, `fgets`, `fgetc`, `fputs`, `puts`,
`fsize`, `lseek`, `errno` and `strerror`.

### The flags of `fopen`

`fopen (path, flags)` opens a file that exists; `fcreate` makes one. The flags have the values of GNU Algol 68:

| Flag | Value | The file is opened |
|---|---|---|
| `file_o_rdonly` | 0 | for reading |
| `file_o_wronly` | 1 | for writing, from its start |
| `file_o_rdwr` | 2 | for both |
| `file_o_trunc` | 8 | and made empty, also with `file_o_rdonly` |
| `file_o_default` | `16r99999999` | for both; else for reading; else for writing |

- `file_o_rdwr OR file_o_wronly` opens for neither.
- `file_o_default OR file_o_trunc` is `file_o_default`.
- A file opened for writing keeps what is not written over.

### Reading and writing one descriptor

It has one place for both. A write lands where the reading has got to, and a read takes what follows the write.

`lseek` starts from that place. A place before the start is refused: `lseek` yields -1, and `errno` is 22.

### Where a call fails

| Call | What it yields |
|---|---|
| `fgets` on a descriptor not open for reading | an empty text; `errno` is 9 |
| `fgetc` there | `eof_char`; `errno` is 9 |
| `fputs` on a descriptor not open for writing | 0; `errno` is 9 |
| `fclose` of a file that could not be written | -1; `errno` has the reason, for example 28 on a full device |

- `errno` stays as it was where a call succeeds. After `file_o_default` it may hold why an earlier way was refused.
- GNU Algol 68 leaves other values in `errno` behind calls that succeed, and none for a read of a descriptor that is not
  open for reading.

### Sizes

`fsize` tells what the system tells: 0 for a pipe and for the files of `/proc`, which have bytes all the same. Read such
a file until a read yields nothing.

## How this is checked

- `make check-writes` is the other end of pipes and terminals: which lines have come when the program waits, how many
  writes there were, answers line by line, ill-formed bytes against Python's decoder.
- `tests/tools/ends-check.py`, in the same target, ends programs on every engine while a worker writes.
- `tests/tools/fullout-check.py` runs programs on a full device and with a limit on the size of files.
- `tests/run`: `outline*`, `flush_book`, `files_held`, `foreign_order`, `files_anew`, `files_flags`, `files_devices` and
  `device_full`. `tests/transput`: `stream_space`, `stream_line_ends`, `stream_over` and `fail_stream_over_*` have the
  line that is held and the one that is out; `stream_end_formatted` has the last line without a newline.
