# Transput in PA/68

PA/68 implements the Revised Report's transput (RR 10.3) once, in PA/68, as part of the
standard prelude: `rt/prelude/transput.a68` (books, channels, files, layout, formatless
transput) and `rt/prelude/formats.a68` (formats and formatted transput), spliced into
`rt/prelude/standard.a68` by `gen_standard.py`. The reference engine interprets that text and
the C backend compiles it with every program (dead routines are pruned), so both engines
share one implementation. The engines provide only system holes: descriptors (`fopen`,
`fcreate`, `fclose`, `fputs`, `fgets`), the opaque handles of `FILE` and `CHANNEL`, the three
hidden fields of `FORMAT`, and `transput error` (the Report's `undefined`).

## Books, channels, files (RR 10.3.1)

A `FILE` is an opaque value holding one `INT`, the handle of a *view* (`Pa68View`); a
`CHANNEL` is a channel number (1 stand in, 2 stand out, 3 stand back, 4 an associated text).
The Report's `FILE` (RR 10.3.1.3.a) is a structure whose book, text, format, moods, `opened` and
position are names, and whose string terminator, conversion key and event routines are plain
values: after `FILE f2 := f1`, `reset (f1)` resets `f2` too and `close (f2)` closes `f1`, but
`on line end (f2, p)` and `make term (f2, ",")` change `f2` alone (the Report's examples in
10.3.1.3.cc and gg). So a view names the record that every copy shares (`Pa68File`: the book,
the moods, the position, the format, the possibilities) and holds the values of its own: the
terminator, the seven event routines and their witnesses. Opening gives the name a view with the defaults (also `open (f, "", stand in
channel)`, which shares the standard input's record); a routine that changes a value gives the
name a copy of its view, at every call, since nothing tells whether another `FILE` holds the
view; the events read the view of the file where they happen. Until X124 a `FILE` held the
record's handle, and a copy shared everything. `tests/run/file_copies.a68`. A book is the
Report's: pages of lines of characters, with a current position and a logical end, moods and
possibilities. The record keeps the positions under the Report's names: `cpos` (RR 10.3.1.3.a) and
`lpos` (RR 10.3.1.1.a) are values of `Pa68Pos`, the Report's `STRUCT (INT p, l, c)`, and are
compared with its operator `BEYOND` (RR 10.3.1.1.d), page first: the logical file has ended when
`lpos` is not beyond `cpos`, writing moves `lpos` when `cpos` gets beyond it, and `set` refuses
a position beyond `lpos`. Four kinds exist:

* output streams (stand out, `establish`/`open` on the stand out channel): characters go to the descriptor as they are put,
  where the line being written is held until it is ended (see "The line of an output stream"); positions are
  counted;
* input streams (stand in, `open` for reading): lines are fetched with `fgets` as the
  position advances, so standard input works interactively, and so does a named pipe (X151: "When a file is read");
* memory books (`create`, `associate` with a string, stand back, the Report's scratch book, and a file established
  or opened on the stand back channel, see "Books on the stand back channel"):
  random access over the lines of the text in page order, with the index of each page's first
  line; they grow as they are written;
* books of fixed size (`associate` with rows of characters, RR 10.3.1.4.e): the rows are the
  text, read and written in place.

The moods a file has where it is opened are the Report's (X214; RR 10.3.1.4.b to e, spreads 075, 076): `establish`
and `create` give write mood; `open` gives read mood where the file can only be read (the stand in channel), write mood
where it can only be written (the stand out channel), and none where it can be both (a book on the stand back
channel; `stand back` itself, which the Report opens, 10.5.1.c); `associate` gives none; `reset` gives the moods
`open` gives (10.3.1.6.j). A layout routine (`space`, `newline`, `newpage`, `set`, and `set char number` through
`space`) reads where the file is in read mood and writes where it is in write mood; where it is in neither it is
undefined (10.3.1.6.ee, spread 078): `F-transput`, "a layout routine on a file that is neither read nor written".
`put`, `get`, `putf`, `getf` and the binary routines set the mood themselves. `set` takes the position to the
logical end before it calls the routine for the logical end, and sets the mood again behind it; a number below 1 is
undefined (10.3.1.6.i), and so is a place inside the logical file beyond its line: `set` and `set char number` take
a character number up to the place behind the line's bound, which is what reading may consume where the file is in
read mood (the line's characters, on a book in memory as on a stream) and what writing may fill otherwise (its room;
RR 10.3.1.6.i, k: c of the book bounds and one, spread 080; the review of X214: both took the room of a book in
memory, which has none, also while it was read). A line more than one behind the last line of its page is
undefined too (RR 10.3.1.6.i: l of the book bounds and one; the page's lines, RR 10.3.1.5.e):
`F-transput`, "set beyond its page" (`tests/transput/fail_set_page.a68`, `fail_set_page_rows.a68`). Until X214 a file that could be read and written was taken as
written by a layout routine without a mood, and `set` called the routine for the logical end with the position where
it was, also for a number below 1 (`tests/transput/moods.a68`, `fail_mood_associate.a68`, `fail_mood_reset.a68`,
`fail_mood_set.a68`, `fail_set_beyond_line.a68`, `fail_set_char_number_read.a68`).

The files a program has opened are a table of the names of their records (`pa68_files`), and a record stays
where it was made. A transput routine works on the record of its file through many calls, some of which are the
program's own: a routine of the transput list, an event routine, the unit of a replicator. Until X61 the table
held the records themselves and copied them into a row of twice the size with the ninth file (the seventeenth,
...); a routine that was working on a file then went on with the record of the old row, and what it noted of the
file's format (how far it is read, the picture taken ahead, the format of a format pattern) was lost to the
table: the next call wrote under a picture that had been used already. `tests/transput/files_within.a68`.

### `associate` (RR 10.3.1.4.e, ee; assessment A-3, decision D64)

`associate` takes one of four names: `PROC (REF FILE, UNION (REF [] [] [] CHAR, REF [] [] CHAR,
REF [] CHAR, REF STRING)) VOID`. The first three are the Report's (its text has `REF [] [] [] CHAR`
and lets a name of a page or of a line be rowed, RR 10.3.1.4.ee); the fourth is PA/68's own.

*Rows of characters* are a book of fixed size: pages of lines of characters with the bounds of the
rows, whose lower bounds must be 1 (another one is the failure `F-transput`). A name of rows of rows
is one page, a name of a row one page of one line. The file reads and writes the rows themselves:
what is put stands in the row at once, what the program assigns to the row is what the file reads
next, and what is not written over stays. The logical end stands behind the last page from the
start (RR: `(UPB sss + 1, 1, 1)`), so the whole text can be read at once, `space`, `newline` and
`newpage` move on and write nothing, and `set` takes any position of the book. (The Report's `newline` spaces to the
end of the line only on the line of the logical end of a book that is not compressible, RR 10.3.1.6.c, spread 079:
there is no such line in associated rows; `tests/transput/associate_newline.a68`, the review's z01.) The file can be
reset and set, read and written, not transput in binary, and is not compressible. What does not
fit is an event: beyond a line the line end event (default: the next line), beyond the last line
of a page the page end event (default: the next page), beyond the last page the physical file
end event on writing and the logical file end event on reading (default of both: the failure).
An event routine that prints the row and resets the file makes the row a buffer of lines, which
is how the Report's own example program uses it (`tests/transput/associate.a68`,
`fail_associate_end.a68`, `fail_associate_bounds.a68`).

The file keeps the name it is given, so the name may not be newer in scope than the file: the
Report's `associate` assigns it to a field of the file (RR 10.3.1.4.e with 5.2.1.2.b). Rows or a
string of a range that ends before the file's does, and above all what a local generator makes
among the parameters (`associate (f, LOC [1 : 2] [1 : 3] [1 : 8] CHAR)`: the storage is given
back when the call has ended, RR 5.4.3.2.a), are the failure `F-scope` when the file is
associated. Until MC34 nothing was checked, and the file read and wrote storage that was
something else by then (`fail_associate_scope.a68`, `fail_associate_scope_string.a68`).

*A string* is a book that grows: the string's text is taken when the file is associated (pages
end at form feeds, lines at newlines; a text that ends in a newline has its logical end at the
start of the line behind it), and the string receives the text of the book up to its logical
end at every `newline` and `newpage` that is written and when the file is closed. Between those
moments the string does not show what was put; a file that was only read leaves its string as
it was. Handing the text over copies it, so a long text written line by line into a string
costs a copy of the text per line: rows of fixed size, or a scratch file (`create`), cost
nothing of the kind. Until 2026-11-13 the string received the text only at `close`, and a
newline written last was missing from it.

A book is in the chain of backfiles from the closing of its file on (RR 10.3.1.4.ff). So while a file puts to a book
no other file opens it, and a book that some file has open is neither opened for putting nor established anew
(RR 10.3.1.4.cc, dd): such an `open` or `establish` yields 16, the system's number for a device that is busy, and
leaves the file as it was. Several files may read one book. A book is matched by its identification string as
written. The rule is the prelude's, so every engine has it; below it the descriptors of one path share the file as
those of a process do, in the reference interpreter too (`tests/transput/books.a68`, `tests/run/files_shared.a68`).
What was put into a file that is never closed is in the file when the program has ended.

A memory book keeps its pages. `newpage` while writing on the last page completes it and begins
the next behind it (RR 10.3.1.6.d); on a page inside the text it moves to the page that follows;
while reading on the last page it moves to the logical end and begins again, and meets the logical
end there: the routine for the logical end is called by the `newpage` (X214; spread 079), as
`newline` in read mood in the line of the logical end calls it (10.3.1.6.c); until X214 the routine
was called at the next read. A stream that is read has one page, and `newpage` reads it to its end
(it went on in the next line until X214); `tests/transput/newline_end.a68`, `fail_newline_end.a68`.
The end of a page inside the text
is the page-end event, whose default action is `newpage`. In an associated string a form feed
ends a page and a newline a line: the lines of a completed page each end in a newline and the
page in a form feed, which is the text an output stream writes for the same calls
(`tests/transput/pages.a68`). Until 2026-11-10 a memory book had one page, and writing after
`newpage` began again at its first line.

The sizes `establish` gives (RR 10.3.1.4.b, cc; D111, X150) bound the book it makes, a stream on the stand out channel
as a named book on the stand back channel: `p` pages (`maxp`) of `l` lines (`maxl`) of `c` characters (`maxc`). A page
ends behind its line `l` (the page-end event, whose default is `newpage`), and a position on a page behind page `p` is
the physical file end (RR 10.3.1.5.h): the event `on physical file end`, whose default is the failure "the book has no
page left (the physical file end)", as for a book of fixed size. Behind the last page every page has ended (the
Report's book bounds give it no line, RR 10.3.1.5.e), so a character written there after a `newpage` on the last page
is asked for by itself and meets the physical end. Writing never extends the book (put char writes into the text,
RR 10.3.3.1.b). A size not above 0 is no bound, for the pages as for the lines and the characters: an
extension of PA/68's (the Report's book of no pages has no position at all). `create` has no bound (the channels'
largest position is unbounded), nor have `open` and `associate` with a string. A named book opened again in the same
run has the bounds `establish` gave it (X214b: the prelude keeps them by the book's identification and gives them again
where `open` links a file with the book, RR 10.3.1.4.cc, dd); one established in another run has none, since the host
file keeps the text and not the sizes: a difference from the Report's book, which keeps its bounds
(`tests/transput/named_book_bounds.a68`). Until X150 the pages were not kept, and a named
book's lines were not bounded either (`tests/transput/establish_pages.a68`, `fail_pages_*.a68`).

A string is read up to the terminator the file has at each character (RR 10.3.3.2.a: `term of f` is asked at
every character, spread 086): a routine that `check pos` calls at the end of a line may make another, and the string
goes on in the next line up to the new one (the review of X214: the terminator was taken once a string;
`tests/transput/term_in_routine.a68`).

The Report's distinction between a line's content and its room matters for memory books: reading stops at the content,
writing may fill the room (`maxc`). A line longer than its room (the text of a named book's host file, where the book is
opened again in the run that established it and has its bounds again; until X236 also a line that a format wrote behind
its end) is read as far as its room, and no place behind its room is taken for good, by a reader or by a writer: the
Report's `line ended` asks the book bounds (RR 10.3.1.5.f, spread 077; X214: until then `pa68_ahead` took such a place
for good; `tests/transput/line_room.a68`). Only the line of the logical end has the room: every book in memory is
compressible (a book of fixed size is not), and the Report's `newline` (`newpage`) shortens the line of the logical end
to its characters where it leaves it (RR 10.3.1.6.aa, c, d), while a text read in has lines of their own lengths (aa).
So a line before the line of the logical end has its characters as its book bounds (RR 10.3.1.5.e), for a writer as for
a reader (`pa68_line_room`): a character behind them finds the line ended (formatless output takes it to the next line
by the default newline, a format calls the line-end routine), a number given to `put` that is wider than the line is
undefined (RR 10.3.3.1.a), and `set` and `set char number` take no place further than the one behind the line
(`tests/transput/compressed_lines.a68`, `fail_compressed_value.a68`, `fail_set_compressed.a68`). `newpage` at the
logical end shortens its page the same way (RR 10.3.1.6.d): where the line of the logical end holds no character the
page ends with the line before it, also where that line is the empty one a text read in left behind its last newline
(`tests/transput/newpage_read_in.a68`). `check pos` is the Report's (RR 10.3.3.2.c, spread 087; X150): a good page
first, which asks the logical end of a reader, the physical end of a writer and the end of the page, with `newpage`
where the page-end routine yields false; then the line-end routine, again while it yields true and the line has still
ended; no default newline (the Report's `next pos` is what formatless transput uses to move on). A routine that yields
true is asked again while the line or the page has still ended, as the Report has it, and one that yields true and
changes nothing of the file fails (decision D118, X213: "An event routine that changes nothing", below); until X213 such
a routine was given up, once in a call of `check pos` and after a hundred calls elsewhere, and the transput went on (at
the physical end it failed as without a routine). The default line-end routine is not called: it yields false and
changes nothing, and the tests before it have asked what a good page would ask behind it (a line read as a string paid a
tenth more for those, X150's review). So a string that is read where a newline has taken the position behind the last
line of a page goes on at the next page (`tests/transput/read_page_end.a68`), and a format that writes behind the last
line of a page writes on the next. Until X150 `check pos` called one event routine and nothing else. A character under a
format is written where `check pos` leaves the position, as the Report's `put char` writes it (RR 10.3.3.1.b, spread
084): at the physical end it finds no line beyond the book, and where the line has ended and its routine (the default,
or the program's) did not mend it, `put char` is undefined; both are `F-transput` ("the book has no page left (the
physical file end)", "writing beyond the end of the line"), as a character read there is (`get char`, RR 10.3.3.2.b,
spread 086: "reading beyond the end of the line"). `check pos` makes no newline of its own (RR 10.3.1.6.dd, spread 078:
the default actions of the events are "except in the case of formatted transput"): a format that writes past the end of
a line where no routine mends it fails, and a routine that makes a newline mends it, whether it yields true (`check pos`
asks again and finds a good line) or false (the character goes on behind the newline). Formatless transput (`put`,
`get`, a general pattern) and the alignment `x` go through `next pos` and `space`, whose default action at a line end is
a newline. The standard output, `create` and strings as books have no bound on the line of the logical end (a line
before it has its characters, above); `establish` with a number of characters and rows of characters have one. Until
X236 such a character was written behind the end of its line (a stream's line grew beyond the characters `establish`
gave it, a named book's beyond its room; a book of fixed size refused it as "writing outside the associated text";
`tests/transput/fail_format_line_ended*.a68`, `format_line_end.a68`, `fail_format_read_line_ended*.a68`). The literal a
choice pattern chooses is written in write mood behind its replicators, which may have read the file (put insertion sets
it, RR 10.3.5.1.a, 10.3.5.g), and read in read mood on input; behind the picture's own insertion, staticized there with
its routines, the record is looked up again (the review of X236). Event routines and associated names are stored in the
file table through the holes `primal routine`/`primal name`, which count them as primal. The scope of an associated name
is checked where the file is associated (above). An event routine may be set over any environ and is checked where the
file calls it (X123, decision D74: the Report requires the scope at the setter, RR 10.3.1.3 with 5.2.1.2.b, which would
refuse the common `on logical file end (stand in, (REF FILE f) BOOL: GOTO done)`): where the environ that holds the
routine's storage has ended (its frame has returned, its bracket has been left), the program fails there with F-scope,
`an event routine is called whose environ has ended`. Where the routine is set, the engine takes a witness of that
environ: the age of the routine's frame and of the innermost bracket of the frame around its necessary environ; where
the file calls the routine, it asks whether the witness lives. The reference interpreter looks for an activation with
the routine's frame (the running task's, a task's above it, a live constituent's). The compiled engines keep a registry
of the frames on a stack that event routines were set over: the witness enters the frame, and it leaves where its
routine returns (a routine that is the home of a routine text tells the runtime, while anything is registered), where a
jump arrives above it on its stack, or with the stack of a fiber that ends; a frame's bytes do not tell (the calls
behind a routine that has returned may occupy its place without writing the word of its age: through C with the
optimiser a dead routine was called so). For the program's and the modules' frames, which are static storage, only the
bracket is asked for. A clause of labels (one that declares nothing, RR 3.2.2.b: an environ of its own) whose label a
routine text or a unit of a format inside it reaches enters two entries of its frame's brackets that hold no storage
(X237): the witness takes the newest bracket not newer than the routine's scope, which is the clause's while it runs, so
a routine that would jump back into a clause that has ended (normally, by a jump, by a completer; a clause entered again
is another environ) fails where it is called, as one over a block does (the jump would end an elaboration of the clause
that no longer exists, RR 5.4.4.2); `tests/run/fail_labels_*.a68`. A loop's control and the specification of an
alternative of a conformity clause are environs without storage of their own too, the loop's one environ for all its
turns (RR 3.5.2 Step 1, 3.4.2.b): a loop whose control an event routine or a routine of a format applies, and an
alternative whose identifier one applies, enter two such entries, and the routine fails where it is called once the
loop, or the alternative's unit, has ended, however it ended (`tests/run/fail_event_loop*.a68`,
`fail_event_specification*.a68`, `fail_format_scope_loop.a68`, `fail_format_scope_specification.a68`; `event_loops.a68`
has those that live). Any other loop and alternative enters nothing (`tests/ir/kept_environs.a68`). Routines of primal
scope (the defaults, texts that need nothing), over the own environ of the program or a module, or over a frozen
environment are always called. Behind a jump to `fin`, or a stop that revokes, every environ of the particular program
has ended (X242): while the postludes are elaborated, the witness of a routine over one says ended (the prelude's
`pa68_fin` tells the engine, by the holes `revoked` and `revoking`, when the revocation begins and which frames the
modules not yet revoked have; those, and environs made since, live). A witness also keeps where its routine was set: a
setter (the seven `on ...` routines; `putf`, `getf`, `printf`, `writef`, `readf` for the routines of the formats they
associate) takes the origin of the transput into the witness (the program's innermost call of the transput: the setter's
own call where it is called directly, through a routine variable too, or the call around it), and the prelude brackets
every call of a kept routine (`kept call`, `kept done`); a jump that fails because its clause is no longer elaborated or
is another constituent's names that place, or the routine text where the jump is made within no such call.  The place is
the program's call (a call inside the standard prelude, printf's putf, is no origin: printf's is), and the calls are
those still running: a jump forgets the calls it leaves, and a jump to `fin` or a stop that revokes forgets every call
made before the revocation began (their environs have ended with the particular program). The price is the witness's
third word, paid where views pile up: every setter call gives the `FILE` a view of its own (X124) and no view is given
back, so a loop of setters leaks a view a call, 626 bytes where it leaked 501 natively.  A loop of `on value error`
calls, by rounds against the build before (plain, then with `--opt`): 11 and 8 % slower on the reference interpreter of
the bootstrap stage, 31 and 13 % on the stage-1 one, 11 and 10 % natively, 17 and 11 % through C, 12 % on the compiled
session.  Natively, two million calls over seven placements of the text: 11 to 13.5 %, of which the two holes about 0.5
% and the larger witness about 11 % (`PA68_GC=verbose`: 1003 MB allocated in all where 1253 now, a peak heap of 868 MB
where 1127, collections 413 ms where 461, and the arenas crossed a doubling).  On the stage-1 interpreter, 8000 calls,
it is one collection more, at the end where the heap is largest: 8 collections in 49 ms where 7 took 11 (1.21 million
elements walked where 0.40), of the 54 ms the run takes more (311 MB allocated where 294): so its figure goes up and
down with where the loop's end falls against the collections.  A program that sets its routines a few times pays nothing
measurable.  The transput itself (printf, putf with a dynamic replicator, print) moves by less than 2 % on every engine
but one row: putf with a dynamic replicator, natively with `--opt`, 2.3 % over seven placements of the text (0.8 to 8.3;
print beside it 1.1), where the setter's place and `kept done` are taken through prelude routines of their own (a
parameterless hole that is deprocedured is called through its routine), about forty instructions each. Event routines
are called on the main thread only: transput inside a task is E-EFF-2. `tests/run/event_alive.a68` has the cases that
live, `tests/run/fail_event_*.a68` those that have ended.

A format that a file keeps has the same rule (X132, decision D76): associating a format is
always allowed, and where the file calls a routine of the format (the unit of a dynamic
replicator or of the width of a general pattern, `pa68 next int`; a format pattern,
`pa68 do format pattern`) whose environ has ended, the program fails there with F-scope,
`a routine of a format is called whose environ has ended`. Each routine is judged by its own
environ, the environ necessary for its unit (RR 10.3.4.1.2.c, "the environ necessary for U in
E"; the owner's refinement of D76): where another unit of the same format needs an environ that
has ended, a routine whose own environ lives is called. The scope pass finds that environ for
every unit (the unit stands on its stack of texts while it is walked, beside the format text,
which needs what any of its units needs: the scope of the `FORMAT` value), and the lowering makes
the routine of the unit a child of the routine that owns it, with its scope, as it does for a
routine text (`format text`); `pa68scope` prints it for every unit (`format unit`,
`tests/scope/format_units.a68`). The witnesses are X123's, one a routine, taken where the format
is begun in a state of the file (every association, and the format of a format pattern) before
the routines are made primal. A format without routines is never asked; a routine that needs
nothing of the ranges around (`$ n (3 + 0) d $`: primal scope) always lives. A picture that a
flush takes ahead is staticized there (X130), so a routine of it over an environ that has ended
fails at the end of the call that took it; a choice literal's routine is called, and asked, where
the value chooses it. What it costs, natively
(the least of five runs pinned to one processor, the builds in turns, build/validation/x127/r3/bench/table.txt;
a defects run of another agent beside): a value under a picture with a replicator, the format given
in the call, within the table's noise of the series before X132 (200000 values: 0.480 s for 0.461,
through C 0.300 for 0.308; with four replicators, a witness each, 0.365 for 0.367); the format
given once 0.440 for 0.460.

The registry of the frames on a stack that event routines and formats were set over keeps, for
every stack, the entries of its frames ordered by their places, the oldest frame first: a frame is
found by halving after a look at the last entry, which is the frame watched or ended in the common
case, and the entries below a stack pointer that a jump arrives at go from the end. Frames end in
the order of their stack and a recursion watches them in that order, so a recursion that writes
under a format over its own frame at every level costs what it did before X132; the first form of
X132 scanned the whole registry at every witness, question and return. What it costs, in the same table: a recursion 16000 levels
deep that writes a value under a format over its parameter at every level 0.042 s natively
(0.042 before X132, 0.325 with X132's first form), 64000 levels 0.167 s (0.162, 4.7), through C
with the optimiser 0.022 and 0.096 s (0.021 and 0.091; 0.25 and 3.8); 50000 values under the format
of the deepest of 10000 levels 0.130 s (0.125, 0.92).
`tests/native/watch_order_test.c` drives the registry against a model, `tests/tools/watchcost-check.py`
bounds its cost.

`tests/run/format_scope_alive.a68` and `format_scope_own.a68` have the cases that live,
`tests/run/fail_format_scope_*.a68` those that have ended (a block, a routine that has returned, one left by a jump, a
later activation at the same place, a constituent of a parallel clause, a format pattern, the width of a general
pattern, reading, a literal of a choice, routines of one format over environs of which one has ended, a loop's control,
a conformity clause's specification); `tests/repl/formatscope.in` a format over a variable of the session kept from one
input to the next.

### An event routine that changes nothing (RR 10.3.1.3, decision D118, X213)

An event routine that yields true says that it has mended the condition it was called for. The Report then asks the
condition again, and calls a routine again while it holds: `get good file`, `get good page`, `get good line` and
`check pos` loop (RR 10.3.1.6.e to g, 10.3.3.2.c, spreads 079, 087), the item of `put` waits for room on its line
(10.3.3.1.a, spread 084); and where a format has ended and the format-end routine gives no other it calls `undefined`
(10.3.5.b, spread 096). A routine that yields true and changes nothing makes the Report loop for ever. By the owner's
decision D118 it is a program failure in PA/68, on every engine: where the routine has yielded true, the condition still
holds at the same position and nothing of the file has changed, the program fails there with `F-event-not-mended` ("the
routine given to on line end yields TRUE and changes nothing of the file (page 1, line 1, character 5)"). At a format's
end the format alone decides: a routine that yields true and has given the file no other format has mended nothing,
whatever else it changed ("the routine given to on format end yields TRUE and gives the file no other format"), and one
that has closed the file or given it a book without a format has given it none; one that gives the file a book with a
format goes on with that. The failure is positioned at the program's call of the transput or layout routine during which
the event arose, and its message names the position in the file (Foundation 3.8): every call outside the standard
environment whose routine's mode reaches FILE, CHANNEL or FORMAT (`print`, `read`, `write`, `printf`, `readf` among
them), but for a call of a routine the program declares with a routine text, and every formula whose operator's mode
does (`OP (REF FILE) VOID SP = space; SP f`), is bracketed by the lowering with the origin of the transput, a word of
the fiber that runs it (the holes `transput origin`, `transput origin now`, `transput origin back`); the prelude's own
calls are not, so the origin of `print`'s `put` is the call of `print`, and of nested calls (an event routine's, a
routine of a format, a routine of the program's) the innermost one counts. A clause whose labels a jump out of such a
call can reach (from a routine text, a unit of a format or the bound of a mode inside it) sets the origin back at each
label (`tests/transput/fail_origin_*.a68`, `tests/repl/transput_origin.in`). A routine that has changed something of the
file, or after which the condition no longer holds, goes on as the Report says: it is asked again, or the transput goes
on, or `undefined` is called (`F-transput`). No count of calls stands anywhere: until X213 a routine that yielded true
was given up after one call in a call of `check pos` and after a hundred elsewhere, and the transput went on (at the
physical end it failed), so that one program ran differently on implementations with other counts (decision D118).

The state of a file (Foundation §3.8) is what a routine can change of it that the Report's routines read (RR 10.3.1.1,
10.3.1.3), taken before the routine is called and compared behind it (`pa68_shot`, `pa68_unchanged` in
`rt/prelude/transput.a68`):

* the view of the `FILE` value by what it holds (decision D75: its event routines with their witnesses, its terminator,
  the record it views). Every setter gives the `FILE` a new view whatever it is given, so the views are compared by
  their contents: a terminator made again, the routine it has given again change nothing; two routines are the same
  where they are the same text over the same frame (the hole `same routine` of the engines; the review of X213);
* the current position;
* the logical end, which is the extent of the book: where a book in memory or of fixed size was written behind its
  end, where a stream that is read has fetched another line;
* what was written through the file: a count of the characters and runs of characters by every way they reach it
  (formatless and formatted; a blank that `space` writes is written at the logical end alone, which moves with it, and
  is not counted by itself), so that a routine that wrote and came back to where it was has changed the file. A value
  of no characters writes nothing;
* the moods (read and write, character and binary). The state is compared where the Report asks the condition again:
  behind the set mood of its loops (`get good file` sets the mood before it asks, RR 10.3.1.6.g), so a routine that
  only turned the read or write mood has changed nothing there (the review of X213);
* the format: how many formats the file has been given (an association) and the place reached in the current one: the
  position in its text and the turns that are left of its collections, and where a format pattern has given one, the
  same of every format that is open (`pa68_place`). The place is compared, not the values that passed through it: a
  format that has begun again and come to the same place is where it was. A picture that a transput of no values has
  taken ahead is not reached, since no value has used it.

Reading changes nothing, and neither does a movement of the position that is taken back: a routine that has read, or
has moved, and stands where it was called (by `backspace`, `set` or `reset`) has left the file as it was.

Every condition an event is called for (the logical, physical, page and line ends, a value that does not fit the
rest of its line, an exhausted format) is a function of that state, but the end
of a stream that is read: that is asked of its descriptor again before the state is compared, not of an end it
remembers, since the routine may have waited for more input (a terminal on which more is typed after the end of
the input, a named pipe written again, a file that grows). Where the descriptor has more, the stream has fetched a
line and its logical end has moved; where it has nothing, the state is as it was and the program fails.
`tests/tools/mended-check.py` (in `make check-writes`, and for the interpreter that PA/68 built in
`check-fp-stage1`) is the peer of a program that reads a named pipe and a terminal: the routine for the logical end
waits for a word (on a pipe) or yields true at once (on a terminal, whose next read waits for the next line), and the
peer gives a further line, or none.

The value-error routine is not judged: the Report asks nothing again behind it, and true passes the value over (the name
keeps its value; RR 10.3.3.2.a, 10.3.5.1.a, 10.3.5.2.a). Nor is the routine for character errors on input: the Report
tests its suggestion once, and a suggestion that is not expected is undefined (`F-transput`, "the routine given to on
char error suggests a character that is not expected"; the Report's `!`, 10.3.3.2.a, spread 085, and `indit string`,
10.3.5.2.b), whatever the routine changed; behind an insertion read and an alignment `q` (RR 10.3.5.h, i) it is not
tested. A routine that changes the file every time and never mends loops as the Report's does.

What replaced the counts: `set char number` to a place beyond its line (beyond the line's room and the place behind
it, RR 10.3.1.6.k, spread 080) is undefined (`F-transput`, "set char number beyond its line"; a guard of a million
steps ended its loop until X213), and a number wider than its line under formatless output is undefined before the
line-end routine is asked (RR 10.3.3.1.a: "a value is wider than its line"; `put` wrote it behind a hundred newlines
until X213). The routine for character errors that yields true with a suggestion that is not expected took the
default suggestion until X213; the format-end routine that gives the file another format which is exhausted in the
same search for a picture is undefined (the Report's `format ended`; it was asked again).

The format end has no count of restarts either (the review of X213): a format-end routine that yields false restarts the
format as often as the Report does (RR 10.3.5.b, spread 096) while the restart transputs something, a character or a
value. A format end met again with nothing of the file changed since the last one (nothing transput, the same format and
cursor) fails with `F-event-not-mended` ("the routine given to on format end restarts a format that takes no value and
changes nothing of the file"): the Report would restart it for ever (the orchestrator's reading of D118 for the
routine's false, to be told to the owner). Until the review the second restart without a picture was refused
(`F-transput`, "the format has no picture for a value"), also where the restarts wrote. The failure does not wait for a
replicator or a format pattern that would yield another value, and with it a picture, at a later restart.

`tests/transput/event_mended.a68` (routines that mend, routines that change one thing of the file and are asked again:
what was written by a string and by a character, the format and the place reached in it, the character and binary moods;
the value-error routine; a file that grows), `event_written.a68` (every way of writing, the position taken back),
`event_paths.a68` (what putf writes, a blank space writes on a stream, a value of no characters written and read),
`event_view.a68` (another routine of the same frame, another terminator: changes), `event_given_other.a68` (another
routine text, and the same text over another environ: changes), `event_places.a68` (every way the place in a format
moves: changes), `format_restarts.a68`, `fail_not_mended_*.a68` (each event the Report asks again: the logical end of a
book and of a stream, the page end, the line end in formatless output, in `check pos` and for a number, the format end),
`fail_pages_true.a68` and `fail_pages_true_formatted.a68` (the physical end), `fail_format_exhausted.a68`,
`fail_format_end_moved.a68`, `fail_format_end_read.a68`, `fail_format_end_closed.a68` and
`fail_format_end_other_book.a68` (a format-end routine that wrote, moved, read, closed the file or linked another book
and gives no other format), `fail_format_end_false.a68` (false behind another book), `format_end_given.a68` (one that
gives another), `fail_char_unexpected.a68`, `fail_char_unexpected_formatted.a68`, `fail_char_suggestion.a68` and
`fail_char_mood.a68` (a suggestion that is not expected, of a routine that changed nothing and of one that changed the
file), `fail_set_char_number.a68`, `fail_value_wide.a68`, `fail_not_mended_term.a68`, `fail_not_mended_itself.a68`,
`fail_not_mended_mood.a68`, `fail_not_mended_given_elsewhere.a68`, `fail_not_mended_given_by_other.a68`,
`fail_not_mended_moved.a68`, `fail_not_mended_read_char.a68`, `fail_not_mended_read_runs.a68`,
`fail_not_mended_empty.a68`, `fail_not_mended_round.a68`, `fail_not_mended_flush.a68`, `fail_not_mended_flush_end.a68`
(a terminator made again, a routine given again, also at another place of the text or by another routine, a mood turned,
a position moved and taken back, characters read and the position taken back, a value of no characters, a format begun
again and brought to the same place, a transput of no values under the format: no change), `fail_format_restart.a68` and
`fail_format_no_picture.a68` (a restart that transputs nothing).

What it costs: the state is taken before an event routine is called and compared where the condition is asked again
behind one that yields true, about 50 ns a call natively (a routine of the program's that mends at the end of every
line of eight characters: 0.338 s where 0.308 s for 4.8 million characters written by `put`); the views are compared by
their contents only where the routine gave the file a new one. Where no routine is called (the default line-end routine
under the formatless output of a string) nothing. The count of characters and runs cannot be told from placement
(characters written and read one at a time: 0.90 to 1.04 times the build before).

### The value of a real that is read (RR 10.3.3.2.a, 10.3.2.2.c)

A real that is read, without a format or under one, is the correctly rounded value of the format of the name it
is read into: 53 significand bits for `REAL`, 24 for `SHORT REAL`, 64 for `LONG REAL` and `LONG LONG REAL` (the
two smallest formats are read as `REAL` and shortened). The Report's `string to l real` takes the digits as a
number and scales it by a power of ten, which rounds at every step; the prelude's readers give the text to the
conversion that denotations have (the hole `text to real`: `real_of_text_fmt` of `rt/core/numtext.a68`, exact
through big integers, ties to even), so a text between two neighbouring values goes to the even one and a digit
more decides. A text beyond the largest value of the format is a value error (`on value error`). The
first-stage reference interpreter, whose `LONG REAL` is binary64, reads a `LONG REAL` in that.
`tests/run/realread.a68`; `tests/tools/realread-check.py` (in `make check-lib`) compares some three thousand texts
an engine with another implementation: Python's conversion for `REAL`, exact rational arithmetic for the format
of `LONG REAL`, whose texts go over its own range. Among the texts: the middle of two neighbouring values written
out exactly (eleven thousand digits for two small `LONG REAL` values), a digit to either side of it, and a
sixteenth of the gap to either side.

The GNU layer (`rt/prelude/ga68compat.a68`) has what GNU Algol 68 gives a program of these routines (X207, its
executables read as a black box): `string_to_real (s, r)`, `string_to_long_real` and `string_to_long_long_real`, the
Report's `string to L real` (RR 10.3.2.1.j, which the Report hides from programs), yielding whether `r` was given a
value, and no `string to int`. Its places are the Report's: `s[1]` is the sign (`"+"` makes the value positive, any
other character negative; a text without an element 1 fails there with `F-bounds`, where GNU Algol 68's executables
end with a bounds error), the digits and points stand from `s[2]` to the times-ten character, which GNU Algol 68 takes
to be `^`, the first point of the whole text and the last digit place the decimal point, and behind `^` the exponent
is the Report's `string to int` of the rest, its first character the sign. A digit is one `char dig` defines: `0` to
`9`, `a` to `f` for ten to fifteen (so `e` is a digit there), a blank for zero. The value is that of the conversion
above, correctly rounded from all the digits, and it is given where it does not round beyond the largest value of the
size. GNU Algol 68's executables differ where the Report's text gives them no meaning: they drop the exponent, read a
blank and a character `char dig` does not define as -1 (that routine leaves its result unassigned there), round at
every digit, keep no more digits than `real width`, and yield TRUE with an infinity at the largest value; here such a
character makes the text no number (FALSE, `r` as it was). `tests/run/gnu_string_to_real.a68` has the edges, worked
out apart from the engines.

### What a conversion costs

The digits of a real and the value of a text come from exact arithmetic on natural numbers of any size
(`doc/floating.md`, "Conversions"). Until X59 every step of that arithmetic made its number anew, and the whole
decimal expansion of a real was made whatever was asked of it: `fixed (1.0e-300, 0, 6)` made 1074 digits and a
megabyte of numbers to write six zeros, and a program compiled through C, which gives nothing back, held that
megabyte until its end. Now a conversion works on rows that are its local storage, and the digits behind the
point are made only as far as they are asked for (X59); and `fixed` and `float`, which put their text together
from a dozen strings, write it once into a row of its length (X60). On the native engine, a call:

| the call | before | the digits in place | the text written once |
|---|---|---|---|
| `float` with 17 digits of a `REAL` near one | 13 µs | 2.6 µs | 0.8 µs |
| the same near 1e290 | 100 µs | 13 µs | 8 µs |
| the same near 1e-300 | 550 µs | 12 µs | 8 µs |
| `fixed` with six places of a `REAL` near 1e-300 | 545 µs | 2 µs | 0.5 µs |
| `float` with 21 digits of a `LONG REAL` near 1e4900 | 25 ms | 1.9 ms | 1.8 ms |
| the same near 1e-4900 | 188 ms | 1.4 ms | 1.4 ms |
| a `REAL` of seven digits read (the conversion with the reading of its characters) | 20 µs | 5 µs | |
| a `LONG REAL` read, exponents to 4900 either way | 1.9 ms | 0.7 ms | |

and what such a call leaves behind in a program compiled through C: 22 KB, then 4 KB, now 0.3 KB for a `REAL`
near one (its digits and its text); 1.5 MB, 8 KB and 0.3 KB near 1e-300; 316 MB for a `LONG REAL` near 1e-4900 and
next to nothing now; 25 KB and half a KB for a `REAL` that is read. `print ((x, new_line))` of 200 000 reals took
3.9 s and 4.7 GB through C; it takes 0.6 s and 0.26 GB, a fifth more than as many integers.

The digits of an integer (`whole_int` of `rt/core/numtext.a68`, every engine's `whole` and the reference
interpreter's `print`) are found by divisions of the host's `INT` where the value lies within the range that the
`INT` of both hosts holds (to 2^31 - 1, X120), and by divisions of `LONG INT` beyond: through C a division of a `LONG
INT` is a routine of the C library, and an integer printed made 7.8 of them, two a digit. Five million
`print ((i, new_line))` natively with the optimiser, the least of ten runs on one processor: 3.08 s before, 2.80 s
since (620 and 560 ns a value). `tests/run/whole_bound.a68` holds the bound and the ends.

What a call costs now is its digits where a number has many of them *before* the point, since
all of those are made (309 for the largest `REAL`, 4933 for the largest `LONG REAL`), or thousands of zeros
before the first digit that `float` wants. A limb of a number takes three nanoseconds at a step, in the runtime
core as the C backend compiles it (the optimiser, tried on the core, takes a fifth off a call and nothing off the
limbs).

A real that is read costs what its digits say, not what its exponent says: `1e-400000` is zero and `1e400000` a
value error at once (they took two minutes and 64 GiB). An exponent no integer holds is a value error by the
Report's text (`string to l real`, RR 10.3.2.2.c).

`tests/run/realdigits.a68` has every digit of some values and the texts whose exponent decides.
`tests/tools/realcost-check.py` (in `make check-lib`) runs conversions compiled through C under limits of time and
bounds on what they leave behind: a result does not show a conversion that makes every digit of a number to
write six zeros, only time and storage do.

### What a value written costs

The Report writes a string character by character: `next pos` before each, then `put char` (RR 10.3.3.1.a).
Until X62 the prelude did so to the letter and gave every character to the system by itself, as a row of one
character; a line of a book in memory was a string of its length, made anew for every character that lengthened
it. Now characters are written in runs. While a file is being written and its page has not ended, the line takes
a number of characters from the current position on (`pa68_room`), and at none of those places has `next pos` or
`check pos` anything to do: so many characters at most are written at once, to a stream by one call, into a book
in memory by one change of its line, and the position and the logical end move by their number. Where the line
takes none (it has ended, its page has, the file is in read mood), a character is asked for by itself as the
Report has it, with the event routines and the default actions. A single character goes to a stream by the hole
that takes a character, and the row of a line in memory grows by doubling (`used` holds how many characters each
line has). On the native engine, and what is left behind in a program compiled through C:

| written | before | in runs |
|---|---|---|
| `print ((s, new_line))`, a string of 24 characters | 7.1 µs, 1.0 KB | 0.9 µs, 0.2 KB |
| `print ((i, new_line))` | 2.8 µs, 1.0 KB | 1.1 µs, 0.3 KB |
| `print ((x, new_line))` | 3.9 µs, 1.3 KB | 2.0 µs, 0.5 KB |
| `print ("a")` | 0.4 µs, 0.1 KB | 0.2 µs, 0.1 KB |
| a line of 20 000 characters put into a book in memory, one by one | 0.6 s (2.4 s through C), 4.6 GB | 6 ms, next to nothing |

What a call leaves behind now is the row of its values (64 bytes a value; `print ((x, new_line))` makes a row of
two) and, for a number, its text and its digits. Of the time of a line, 0.4 µs is the system call that writes it:
a line of an output stream is written out when it ends (below).

A line of a book in memory before the line of its logical end has its characters as its room, which writing
there asks (`pa68_book_room`, over `pa68_memory_length`, the length of such a line in one routine without calls).
`next pos` asks a reader's characters only where the line takes none, a run of characters asks the room once
(`pa68_next_room_of`), a numeric item once a turn, and `set` asks its bounds in a routine of its own
(`pa68_set_bounds`), only behind character 1 or on a page before the logical end's.

Every routine of the transput reaches the file through its record in the prelude's table (`pa68_rec`: the file's
handle, whether the file is open, the element of the table). Until X122 every routine on the way looked it up
again, and a `print ((i, new_line))` did so ten times, a fifth of its time. The routines of the formatless output
look it up where they are entered and hand it on (`pa68_put_item_of`, `pa68_next_pos_of`, `pa68_put_char_of`, the
routines of the good positions); behind a call of a routine of the program (an event routine, a routine of the
list), which may close, open or associate the file anew, it is looked up again where it is next needed, as the
Report's routines reach the file through `f` at every step: by `put` before the next item of its list, whatever it
is, with the moods set on it again as the Report's `put` sets them before every item (RR 10.3.3.1.a).
`print ((i, new_line))` looks it up twice (`put`, `newline`). Natively, the least of five runs, a
value:

| written | without the optimiser | with it |
|---|---|---|
| `print ((i, new_line))` | 639 to 555 ns | 539 to 472 ns |
| `print ("x")` | 181 to 148 ns | 161 to 141 ns |
| `print (("a line of some characters", new_line))` | 489 to 438 ns | 422 to 372 ns |
| `print ((i, " ", i + 1, new_line))` | 1159 to 1008 ns | 1033 to 908 ns |
| `print ((x, new_line))`, a real | 1315 to 1315 ns | 1266 to 1215 ns |

Where the old routines kept the record across such a call (the loops that wait for a good position, `newline`
behind them), they went on with the book they had been given, not with the one `f` holds behind the routine: an
event routine that associated another book was called a hundred times, until the loops' guard gave up, the text
went to the wrong place, and at the physical end of a text the program failed. And `put` set the moods once, where
it was entered: behind a routine of the list that read, the items were written in read mood, over the characters
the text had (`tests/transput/runs.a68` had pinned that), and what was written behind a routine that associated a
string holding text was lost, the book never coming into write mood (`tests/run/transput_refile.a68` has eight
cases). `tests/tools/lookups-check.py` reads the lookups of every routine of the path from the native
text. The input and the formatted transput look the record up as before (a read of an integer: eight times).

A value under a picture cost more than its digits and its characters: every value made the picture it took anew
(and two more to look ahead with), with a string for every literal; every format that was associated made the
state it is read in anew, with four rows for its collections; and the text of the value was put together from
strings. Since X63 the pictures a file works with are taken from spare ones and given back, their rows and
those of a format's state are fixed rows that are replaced by one of twice the size when they are full and
stay, a literal is characters in the store of its picture, and the text of a value is written once into a row
of the places its frames have and from there to the book, at once where the line takes it (`pa68_edit`,
`pa68_edit_string`). A value under a picture makes no storage of its own any more:

| written | before | characters in runs | pictures that stay |
|---|---|---|---|
| `printf (($+d.16d e+3d l$, x))` | 12.0 µs, 8.5 KB | 13.5 µs, 7.6 KB | 6.5 µs, 0.8 KB |
| `printf (x)` under that picture, given once | 11.5 µs, 6.4 KB | 12.4 µs, 5.5 KB | 6.2 µs, 0.5 KB |
| `printf (($+zzzzzd l$, i))` | 7.7 µs, 6.7 KB | 8.4 µs, 6.4 KB | 4.2 µs, 0.4 KB |
| `printf (i)` under that picture, given once | 7.0 µs, 4.6 KB | 7.5 µs, 4.3 KB | 3.9 µs, 0.2 KB |
| `printf (($24a l$, s))` | 9.8 µs, 7.0 KB | 9.3 µs, 6.1 KB | 3.4 µs, 0.4 KB |
| `printf (($g l$, x))` | 7.9 µs, 6.4 KB | 6.0 µs, 5.6 KB | 3.3 µs, 0.8 KB |
| `printf (($l$))` | 3.9 µs, 4.8 KB | 4.0 µs, 4.8 KB | 1.6 µs, 0.3 KB |

What is left behind is the row of the values of the call (144 bytes a value where a format may stand among
them), the two rows of routines of a format text that is elaborated in the call, and the text and the digits
that `fixed` or `float` make for a real. Where the time went, sampled for an integer under a picture before X127: two
fifths in reading the text of the picture again for every value (a picture is staticized whenever it is taken,
RR 10.3.5.b, since its replicators may be routines), an eighth in the system call of the line.

Since X127 a picture without a routine is staticized once for the text of its format. What a picture is, read from a
place of a text, follows from the text alone where no routine stands in it (since X130 the reading that finds where it
ends calls none), and so do where it ends and the routines it holds. The prelude keeps them for every text
(`Pa68FText`: for each place where a picture has begun, where it ends, its integral and format routines, and the
picture itself where it holds no routine and is no format pattern), finds the text where a format is begun (the one the
state had first, then through the chains of a table of 128 heads by a hash of the length and eight characters), and
hands the kept picture to every reader of the place. A text is kept once and never written over: the texts of formats
are the format texts of the program, finitely many. A state names its text by the text's place in the table
(`pa68_ftexts`), not by a name: with a name, the mode of a state spelled a picture and that of a picture its state, in
the mode of every routine on either, which the native compiler spells in full for every descriptor (X130 has the
rule); that cycle cost the native compilation of a line 2.5 % of what it asks for a kibibyte of its
text (with the record of X130 and the places, the series asks 0.6 % less than before X130). A state reads the kept text, which is never written. A kept picture is shared, never given back to the
spare pictures and never written; where a collection the picture ends or a format of a format pattern it exhausts adds
an insertion, the picture is first copied into the reader's own (`pa68_own`). A picture with a routine is staticized
whenever it is taken, its dry reading passed over. A first form copied every kept picture into the reader's: a picture
behind a literal of 240 characters written no times took 1.54 times the bare picture (3.5 before X127); shared, 1.03.
Natively, the least of five runs, microseconds a value (the build before, X130, X127 and the series' top X132; the
format in the call unless said; a picture with a routine is read twice since X130 and X127 does not keep it):

| shape (the format in the call unless said) | build before | X130 | X127 | X132 | with --opt: before | X127 | X132 |
|---|---|---|---|---|---|---|---|
| `printf (($6d l$, i))` | 2.60 | 2.79 | 2.10 | 2.21 | 2.12 | 1.76 | 1.77 |
| `printf (i)` under `$6d l$`, given once | 2.42 | 2.50 | 1.97 | 1.93 | 2.06 | 1.59 | 1.60 |
| `printf (($-d.3d l$, x))` | 3.89 | 4.02 | 2.85 | 2.90 | 3.34 | 2.60 | 2.73 |
| `printf (($9a l$, s))` | 2.56 | 2.56 | 1.96 | 2.06 | 2.21 | 1.72 | 1.78 |
| `printf (($"value " 6d ", " 3x "end" l$, i))` | 4.38 | 4.47 | 3.00 | 3.11 | 3.50 | 2.51 | 2.59 |
| a literal of forty characters before `zd l` | 4.95 | 5.04 | 3.16 | 3.14 | 3.97 | 2.60 | 2.68 |
| ten values under `10 (6d x) l` | 2.30 | 2.23 | 1.63 | 1.67 | 1.75 | 1.41 | 1.39 |
| three values under `6d, x, 6d, x, 9a l` | 2.80 | 2.81 | 2.01 | 2.03 | 2.23 | 1.67 | 1.75 |
| two formats in turn, `6d l` and `3d l` | 2.49 | 2.56 | 2.07 | 2.13 | 2.07 | 1.82 | 1.89 |
| `printf (($n (w) d l$, i))`, `w` of a block | 2.51 | 3.08 | 2.61 | 2.72 | 2.12 | 2.20 | 2.39 |
| the same in a routine, `w` its parameter | 2.33 | 2.90 | 2.47 | 2.62 | 1.97 | 2.12 | 2.20 |
| `printf (i)` under `$n (w) d l$`, given once | 2.21 | 2.80 | 2.40 | 2.34 | 1.95 | 2.03 | 2.07 |
| `readf (($6d l$, i))` | 3.10 | 3.15 | 2.58 | 2.61 | 2.79 | 2.38 | 2.32 |
| `readf (i)` under `$6d l$`, given once | 3.08 | 3.18 | 2.63 | 2.65 | 2.66 | 2.32 | 2.26 |
| `readf (($3d.3d l$, x))` | 7.85 | 7.93 | 6.98 | 7.49 | 7.82 | 7.13 | 7.32 |

`tests/transput/format_kept.a68` (eleven cases: pictures met again with and without routines, collections repeated
three times, once and no times, two texts alike but for their routines, texts of one length that differ, a file that
keeps its format while sixty-four texts of one length and one chain are begun twice on another, format patterns, the
insertion of a format pattern's format, reading, a kept picture taken ahead that a new format gives back before a
picture with a routine and a collection, and the same inside the reader through a format-end routine left by a jump;
worked out from the Report's routines, the build before agrees); `tests/tools/piccost-check.py` (in `make
check-lib`: a picture behind a literal written no times against the bare picture, the format given once and two
formats in turn, the build before takes 3.5 and 2.4 times, X127 1.03 and 1.3; and two hundred formats in turn
against one of them, which a chain that is not walked takes to 2.4 times, X127 1.14).

`tests/transput/runs.a68` writes across the ends of lines and pages into every kind of book, with event routines
that mend, that do not, and that say they did; `tests/transput/pictures.a68` has the cases in which a row grows,
a state or a picture is used again with other contents, a picture is in use while another transput takes one, a
routine that holds one is left by a jump, and an event routine leaves the file in read mood in the middle of a
picture. `tests/tools/putcost-check.py` (in `make check-lib`) bounds the time of such programs and what they
leave behind when compiled through C.

A line of five items printed makes seven calls of the system layer, and each takes the layer's lock.

### What a value read costs

The Report reads a number character by character into a string and converts the string (RR 10.3.3.2.a: `read dig`,
`read num`, `read real`, `string to int`), and a string likewise up to a terminator or the end of its line. Until
X77 the prelude did so to the letter: a new string for every character that was appended, a row of one character
wherever a single character was tested (`" "`, `"."`), 17 blocks for an integer of five digits. And a stream
that was read kept every line it had read, in a flexible row of strings that was copied, strings and all,
whenever it grew: a text was held four times over while it was read.

Now the characters of the value that is being read stand in one row of the routine (twice the size when it is
full), and the conversions read them there. Characters are read in runs, as they are written: while a stream or
a book in memory is being read, the line has a number of characters from the current position on
(`pa68_ahead`), and at none of those places has `next pos` or `check pos` anything to do; so the digits of a
number, and the characters of a string up to a terminator, are taken from the line as far as they stand there,
and a terminator met there stays unread. At any other place (the end of a line, of a page, of the text; a book
of fixed size) a character is asked for by itself as the Report has it, with the event routines. And a stream
that is read holds one line, the last it has fetched (its position never returns to an earlier line: it can be
neither set nor reset): a text is read in the storage of its longest line. On the native engine, and what is left
behind in a program compiled through C, for 200 000 values:

| read | before | now |
|---|---|---|
| `read (i)`, an integer a line | 3.3 µs, 1.4 KB | 2.1 µs, 0.3 KB |
| `read (i)`, ten integers a line | 3.3 µs, 0.9 KB | 1.7 µs, 0.1 KB |
| `read (x)`, a real a line | 8.7 µs, 1.9 KB | 7.1 µs, 0.4 KB |
| `read ((s, new_line))`, a line of 42 characters | 15.3 µs, 4.1 KB | 2.7 µs, 0.9 KB |
| the most storage in use while 200 000 such lines are read, natively | 313 MB | 22 MB |

What a value leaves behind now is the row of the values of its call and, for a line, what the system layer makes
when it fetches it (the characters of the line; since X151 the bytes are the reader's window, which keeps 64 KiB and
not the file: "When a file is read"). Most of the time of a real is its conversion.
Values read under pictures are as they were (`pa68_indit_string`: the roadmap).

Since X125 `get` looks the record of its file up where it is entered and hands it on to the routines of its path, as
`put` does since X122 (above, "What a value written costs"): a read of an integer looked it up five to eight times
(at the entry, to set the read mood, in `next pos`, at every character asked for, in `check pos`, in `backspace`, to
set the read mood behind the item), and its routines held the one taken at the entry across the routines of the
program they call; a routine of the list or an event routine that gave the file another book left `get` reading the
old one. Now the record is looked up again before an item behind a routine of the list, behind an event routine that
`check pos` or `next pos` calls, behind the routine for character errors and behind the value-error routine, as the
Report's `get` reaches the file through `f` at every step. Three things follow the Report's text (RR 10.3.3.2.a, b,
spreads 085, 086) where `get` did not: the read mood and the character mood are set before every item, a routine of
the list included; a character read ahead goes back before the value-error routine is called, which can then read it;
behind the routine for character errors and the value-error routine, and where `check pos` has called an event
routine, the read mood is set again (the Report's op `!` and `get char`). Reading is 0 to 15 % faster (natively, with
and without the optimiser: a million integers one a line 3 to 5 %, ten a line 6 to 15 %, four million characters 13
to 14 %, lines and reals 0 to 3 %). `tests/run/transput_get_refile.a68`; `tests/tools/lookups-check.py` reads the
input's routines from the native text too.

Since X126 the formatted transput does the same: `putf` and `getf` look the record up where they are entered and hand
it to the routines of a value's path (`pa68_edit_string`, `pa68_indit_string`, the insertions, the alignments, which
use `space`, `newline`, `newpage` and `set char number` on a record). It is looked up again behind every place where
the program's code runs: behind `next picture` (the replicators, the parameters of general patterns, the format-end
routine), the routine of a format pattern, the `put` or `get` of a general pattern, the value-error routine, the
routine for character errors, the event routines of `check pos` and of the alignments; behind a routine of the list
before the next item. Where the format-end routine has given the file another book, `next picture` goes on with that
file's format, as the Report's `get next picture` does through `forp of f` and `format of f` (RR 10.3.5.b); it
reported "the format is exhausted". Before, a routine that gave the file another book left the format's state on the
old record while the characters went to the new book: a later `putf` without a format found none. And a character
written by itself under a format sets the write mood behind `check pos`, as the Report's `put char` does (RR
10.3.3.1.b, the copy of `edit string`, 10.3.5.1.b): an event routine that read from the file left the rest of its
frame in read mood, each character asking whether the book had ended. `set char number` kept the record of its
entry across `space`, whose event routine may give the file another book: its loop then tested the old position until
its guard ran out. A value written under a format is 1 to 4 % faster, a value read 5 to 11 % (natively, with and
without the optimiser). `tests/run/transput_getf_refile.a68` (seventeen cases).

A value read under a picture (RR 10.3.5.2.b `indit string`) was put together by joining every character to a string,
and the sets of characters some frames expect were put together for every character (a zero frame's digits with a
blank, a sign mould's signs with a blank, `flip + flop`, a point rowed to a string). Since X131 `pa68_indit` reads
into a row of `pa68_get_edited` with a place for every character the frames can read (two for a replication of an
exponent or complex frame, one for the sign), yields where the Report's string begins (2 where the pattern has no
sign), and a frame's set is a row given once with a truth value for a blank beside it. A character joined to a string
did not make a string every time (the strings of a STRING variable grow in place, as X77 found), so what this saves is
small: 200000 integers read under a picture, the format in the call, leave 156 MB behind through C where they left
173, 200000 reals 238 MB where 263 (the cases 4 and 5 of `tests/tools/getcost-check.py`), and the time of a value read
does not move beyond what one table can tell (within 5 %, natively, with and without the optimiser).
`tests/transput/format_read_blanks.a68` reads blanks where the Report takes them (under zero frames before the first
digit, under the zero frames of a sign mould before the sign, a blank suggested by the routine for character errors),
which no test did before.

`tests/transput/get_runs.a68` reads numbers and strings from a stream, a book in memory and a book of fixed size:
values longer than the row they are collected in, terminators, a string that an event routine carries on in the
next line, the line number and a step back after many lines, a last line without a newline, the end by a jump.
`tests/tools/getcost-check.py` (in `make check-lib`) bounds what reading leaves behind through C.

### Conversion keys

A file has a conversion key (RR 10.3.1.3.dd), the table by which characters are converted when they are written and
read. Opening gives a file its channel's key.

`standconv (channel)` yields the key of a channel (RR 10.3.1.2.bb), in the form in which `make conv (f, key)` gives a
file one (RR 10.3.1.3.j): `make conv (f, standconv (chan (f)))`.

There is one key, the one every channel has. Under it a character is its own external character, and an external text
is UTF-8.

So every character can be converted, and the routine for character errors is never called for want of a conversion.

A file that is given its key anew goes on as before. Behind an event routine, that is no change of the file's state.

The modes of a key and of the book it is made for have no mode indications in a program, so a program hands on the key it
is given.

The selectors of the two structures belong to the implementation (`doc/libraries.md`, "Names that belong to the
implementation"). A program that writes structures with these selectors has the same modes, and nothing is promised to it.

Any other key is undefined: `F-transput`, "a conversion key that the library does not provide". So is `make conv` for a
file that is not open.

### Books on the stand back channel (RR 10.3.1.4.cc, dd, ff)

The stand back channel is the one on which everything is possible: a file established or opened on it is linked
with a book that may be read and written, `reset` and `set` at will. The book is in memory; its identification
names the file in which the book lies while no file is linked with it. `establish` makes that file, empty (and
says so where it cannot be made); `open` reads it, with the position at the start of the book and the logical end
behind its text, and does not succeed where there is no such file (a file that tells no size, a file of `/proc`
or a pipe given by its name, is read to its end, X114; a directory is an empty book, as a read of it yields
nothing); `close` and `lock` write the book to it if
anything was put (the Report's book goes to the chain of backfiles then, and "may be output on some external
device"); `scratch` writes nothing, so the file stays as it was made or as it was opened. While a file is linked
with a book, the book is neither established anew nor opened on any channel (the busy status, 16).

The Report leaves the book of a file that is never closed where it is. PA/68 writes the books of files that are
still open when the particular program ends: at its end, and at a jump to `stop` or `fin` that is not inside a
deterministic body or a pure routine text (after the postludes, so that what a postlude puts is in the file).
A program that fails writes none of them, and neither does the end of a session: there a book is written when
its file is closed. (The lowering calls the prelude's `pa68_books_left` at those places, and only in a program
whose text applies `stand back channel` or `chan`: no other program can have such a file.)
`tests/run/backbook.a68`, `backbook_stop.a68`, `fail_backbook.a68`, `tests/mod/bookfin.a68`, `bookend.a68`,
`tests/repl/backbook.in`.

### The line of an output stream (RR 10.3.1.6 `backspace`, `set char number`)

The Report's book has lines in which the position may step back; an output stream has only what it has not yet
given away. So the engines hold the line that is being written: the runtime's system layer for the compiled
engines (`rt/sys/src/lib.rs`, a line for every descriptor that is written), the reference interpreter for the
standard output and in its books. `backspace` steps the position back in that line (the hole `fback`),
`set char number` goes forward by `space` and back by `backspace`, what is put next takes the place of what stood
there, character by character, and a new line or a new page ends the whole line, also what stands behind the
position. `space` before the logical end (behind such steps back) moves on over what stands there and writes
nothing, as in a book (RR 10.3.1.6.a, bb): the position steps forward in the line that is held (the hole
`fforward`); where the line has been written out meanwhile the step takes nothing, and the position moves on
alone. At the logical end `space` writes a blank (`tests/transput/stream_space.a68`). A line is written out unfinished, and cannot be stepped back into afterwards (`backspace` then fails
with `F-transput`), when its stream is closed and when the program ends or fails; when the same file is read,
sized or positioned through any descriptor (`fsize` of the standard descriptors too), so that a reader finds
what a writer beside it has put; for the
standard output also before the standard input is read (a prompt), before anything goes to the standard error,
and after an input of a session; and at the character that takes a line beyond 64 KiB, counted in bytes of UTF-8
(a character that takes the place of another does not; what follows it in the same write begins the line anew),
on every engine (`tests/run/outline_limit.a68`, `fail_outline_limit*.a68`). `newpage` takes the position to the
logical end first (RR 10.3.1.6.d), so behind a step back to character 1 the line keeps its characters and the
newline before the form feed is written (`tests/transput/newpage_stream_back.a68`). The standard error has no
line of its own. `tests/run/outline.a68`, `outline_file.a68`, `fail_backspace_written.a68`,
`fail_backspace_shown.a68`, `tests/repl/outline.in`.

### When the lines are written

The lines that are finished are written as they end only where the stream is a terminal. Into a file or a pipe
the system layer of a compiled program holds them until 64 KiB have come together (a write was a system call a
line: two million lines by `puts` took 0.56 s and take 0.14 s, by `print` of a number 1.79 s and 1.32 s). What a
program itself can tell is as it was, because what is held back is written out

- before the unfinished line, at every event of the paragraph above: what a program wrote is in the file when
  the file is read, sized or positioned through any descriptor, when the descriptor is closed, and when the
  program ends or fails;
- before anything goes to the standard error, for every descriptor;
- before another descriptor of the same file is written, and before a file is opened by its name (it may be
  the same file, made again), so that the lines of a file stand in the order in which the program wrote them;
- before the program may wait, so that it never waits with a line held: before the system is asked for input on
  any descriptor (a line to another process that answers elsewhere) or asked to write to another descriptor
  (whoever reads that one may wait for the line), before every call of a C function (it may wait too, or write
  to a descriptor itself), and before the main thread waits for the functions that constituents of a parallel
  clause are in.

What changes is when another process sees the output: into a pipe it comes in blocks, as a C program's does, and
a program that is killed leaves up to 64 KiB unwritten. `PA68_OUT_LINES=1` in the environment (anything but `0`)
makes a program write every line as it ends, whatever the output is. A program that wants what it wrote seen at a
moment of its own calls `flush (f)`, an extension of PA/68 (D77, X145; C's `fflush`): what it has written to `f`
goes where the file's text goes, as at `close (f)`, and the file stays open with its position and moods. For a
stream that is written that is the lines the system layer holds back for `f` and its unfinished line, which is then
not stepped back into (`backspace` behind it fails, as behind a reader that has been shown the line); for a
string's book the text handed to the string, the unfinished line too; for a book on the stand back channel its
text written to the file its identification names (and again at its close). A stream that is read, the standard
error and a book of fixed size have nothing to give, and a write the system refuses fails at the flush. The
reference interpreter writes the standard output's line and a written book's text to its file there. One more thing moves: where the system
refuses a write to a descriptor that is open for writing (a device that is full), the write that fills the
block says so, or the next write, the `close` or the end of the run (X121, below); a write to a descriptor that is
not open for writing fails at once, as it did.
The reference interpreter built by the bootstrap compiler writes every line as it ends; built by PA/68 it is a
compiled program, and what it writes for the program it runs is held like any other program's.

A file that the system does not take (X99): the close of a file made through the layer of GNU names yields -1, and
`errno` is the system's error number of the write that failed (28 on a device without space), on every engine. The
compiled engines hold the lines of the file and say so at the write that fails or at the close; the reference
interpreter writes the book of a descriptor when it is closed, and said nothing of a failure there until X99. The
descriptor is closed either way.

When the output cannot be written (X121, decision D73: "A program whose output cannot be written because of a
"disk full error" shall receive this exact error"): a write that the system refuses is the program's failure
`F-transput` with the system's own text, status 1, on every engine and for every error a write can have ("No space
left on device" for a device without space, "File too large" where the system limits the size of a file: the
signal that comes with such a write, which would end the program without a word, is held back around the runtime's
writes, X146, as around the bootstrap stage's). Where it is told depends on where the text was held:

- at the write itself, where the engine writes at once: the reference interpreter of the bootstrap stage writes
  every line of the standard output at its end, the compiled engines a block of 64 KiB of held lines; the prelude
  looks at what every write answers (`pa68_emit`, `pa68_emit_char`) and fails there (`standard.a68: error
  F-transput: the standard output cannot be written: No space left on device`, or `the file NAME`);
- at the close of a file that was opened or established on a channel that writes to it, and where a book on the
  stand back channel is written (`the book cannot be written to its file NAME: ...`): `close` does not go on;
- at the next write of that descriptor, where held text was written on another occasion and refused there (before
  the standard input is read, before a C function is called, before something goes to the standard error, when
  the same file is read): the system layer keeps the refusal with the descriptor's line until the program is told;
- at the end of the run for what is written there: `pa68: error F-transput: the standard output cannot be written:
  No space left on device` (`the file of descriptor N` for another descriptor), status 1. Every end of a run comes
  there: the end of the program, the POSIX layer's `exit`, a stop while a function that may wait is out, a program
  that `pa68jrun` runs. A run that has failed already keeps its own failure and status.

A refusal is told once: a program of the POSIX layer that was told by what `fputs` or `fclose` answered and goes
on is not failed again at its end (`puts` answers nothing, so its refusals are told at the end). Between two inputs
of a session nothing is told (a refusal is kept for the descriptor's next write; a session whose standard output
cannot be written ends at its own first prompt, X111). The tools that PA/68 builds are programs like any other: on a
full standard output they end with status 1 and the line above, where the tools of the bootstrap stage say
`cannot write the standard output` and end with 2. `tests/tools/fullout-check.py` runs thirteen programs with the
standard output on a device without space and once more into a file, one of them a third time into a file that
may not grow beyond sixteen bytes with the signal in force, and one that writes nothing, on every engine and at
stage 1;
`tests/run/fail_book_full.a68` and `fail_stream_full.a68` hold a book and a file on such a device,
`tests/run/device_full.a68` the POSIX layer's files, a refusal told at the close among them.

`tests/run/foreign_order.a68` (what the program wrote stands before what a C function writes), `files_held.a68`
(finished lines alone, looked at through another descriptor; a file made again); `tests/tools/writes-check.py`
looks from outside:
two writes for 20 000 lines into a pipe, one a line on a terminal and with the switch, two files written by turns
each with its block, three descriptors of one pipe by turns in the program's order, and a line written to a peer
that is there before the program waits: for the answer in a read of its own, in a constituent's C function, and
in a write to a pipe or a terminal that nobody reads yet.

### When a file is read

The compiled engines read every descriptor, the standard input included, through a reader of the system layer
(`rt/sys/src/lib.rs`, `pa68_sys_get`; X151), beside the lines of the writers. It takes what the descriptor has when it
is asked: one read of the system each time it needs more bytes for the line or the characters asked for (a pipe
answers with what has come, a file with a block of 64 KiB), and it keeps what it has read and the program has not
taken, no more. Until X151 the first read of a descriptor took everything there was and the bytes of the whole file
stayed: a line from a named pipe, or from the standard input given by its name when that is a pipe, came when the
writer closed the pipe, on every engine (the reference interpreter read the file whole at its open), and a file of 61
MB read line by line held 195 MB natively (19 MB now; a thousand files open at once, each read by lines, 1.5 GB
before, 207 MB now). The answer to a call is that call's: never more characters than it asks for and never more
bytes than the room it gives (the review of X151 found a line handed to the next call of `fgetc`, which wrote over its
stack in 9 runs of 40 of a program whose constituents read one named pipe by lines and by characters). The
descriptors of one file that cannot be positioned (a pipe, a named pipe, a terminal) share one reader, so that what one
of them has read ahead is there for the others: the standard input read through descriptor 0 and through
`/dev/stdin` by turns, two descriptors of one named pipe (until X151 the second waited for bytes the first held).

Bytes that are no UTF-8 are read by one rule, the Unicode Standard's substitution of maximal subparts, which the
library's `ENCODINGS` follows (`rt/lib/encodings.a68`; `tests/tools/utf8-check.py` holds it against Python's decoder):
an ill-formed sequence (a byte that begins none, a continuation byte alone, a sequence cut short, a surrogate, too
long a form) is one character, U+FFFD, as far as its bytes could begin a well-formed sequence, and it never takes the
well-formed bytes behind it; no character is made of nothing. Every way of reading has it, `fgetc`, `fgets (fd, n)`,
a line, the Report's `get` and the standard input, on the compiled engines (`pa_utf8_unit` in `rt/c/pa68rt.h`, and
the reader counts characters the same way) and on the reference interpreter, at the first stage since X219 through
the reader of `HOSTTEXT` (`src/sysio/wholefile.c`: a byte a call, the byte that broke a sequence put back by a file
that moves back and kept by a pipe for its next read). Until X151 a byte that began no sequence took the three bytes
behind it (a byte of Latin-1 before `t` took the `t`), and a continuation byte alone left a null character behind;
until X219 the reference interpreter of the first stage read through the library of GNU Algol 68, which took the
letters behind an ill-formed sequence into it.

What the reader holds ahead of the program is the file as it was when it was read. Where the program writes bytes of
the same file that the reader holds ahead, through any descriptor, or makes the file anew (an open that truncates:
`fcreate`, `establish`, `fopen` with `file_o_trunc`), the reader gives up what it holds ahead at its next read and reads
the file at the program's place as it is then, as a read of the system at every character would. A write elsewhere in
the file leaves the window as it is (the review found a file edited in place through two descriptors given up and read
again at every line: 100 000 lines read by one descriptor and written back by another took 0.36 s natively with the
build the review saw, 0.18 s now, of which the writes are the most: what the program wrote is in the file before it
reads the file again, X76). A pipe's bytes are never given up: they have been taken from the pipe. What a C function or
another process writes into a file after the reader has read its block is seen at its next block, as with C's own
buffered reading. A place before the start of a file is refused (`lseek` yields -1, `errno` 22) and the place stays;
until X151 it was the start where nothing had been read. Natively a read costs what it did (400 000 lines by `fgets`
0.04 s, 3.6 million characters by `fgetc` 0.09 s, 400 000 lines by `get` 0.6 s, at 1, 4, 16 and 64 workers alike).

A read of a descriptor that cannot be positioned may wait; on the compiled engines it is a wait of the runtime, as the
read of the standard input is (F6b-3): another constituent of a parallel clause runs meanwhile, and a collection that
another worker needs does not wait for it; a second constituent that reads the same descriptor while the first is
inside its read waits for it in a wait of its own, not in the thread that runs the others. So is the open of a named
pipe, which waits for its other end.

The GNU layer's `fopen` takes its flags (X151; it opened every file for reading alone), which have GNU Algol 68's
values (`rt/prelude/ga68compat.a68`: `file_o_default` 16r99999999, `file_o_rdwr` 2, `file_o_rdonly` 0, `file_o_wronly`
1, `file_o_trunc` 8), and it opens as GNU Algol 68's executables open (what they ask the system, read with `strace`).
`file_o_default` asks reading and writing, where that is refused reading, where that is refused writing, whatever the
refusal (a directory, a file of /proc, a file that may only be read or only be written), and with `file_o_trunc` it is
`file_o_default` (its word holds that bit). Any other flags ask the access their two lowest bits name: 0 reading
(`file_o_rdonly`, and `file_o_trunc` alone), 1 writing (`file_o_wronly`, also with `file_o_rdonly`), 2 reading and
writing (`file_o_rdwr`), 3 neither (`file_o_rdwr` with `file_o_wronly`: the system asks both permissions and grants
neither); with `file_o_trunc` the file is made empty, also where it is opened to be read alone (the system's way).
`fopen` makes no file (`fcreate` does); an existing file opened for writing is written from its start, not made empty.
A descriptor not opened for reading yields nothing to `fgets` and `eof char` to `fgetc`, one not opened for writing
takes nothing (`fputs` yields 0, at once), with `errno` 9. `errno` is set where a call fails and is left where it
succeeds, except that `file_o_default` keeps the error number of the last way it could not take (as GNU's executables
do; they also leave `errno` as it was where a read of a descriptor not open for reading fails, and leave in it what
the C library last failed with after calls that succeed, which PA/68 does not follow). A descriptor opened for reading
and writing has one place for both, the program's: a write lands where the reading had got to (not where the reader
had read ahead), a read takes what follows what was written (the lines the descriptor holds are written out first, as
before any read of the same file, X76), and `lseek` starts from it.

The reference interpreter's descriptors are its host's since X151 (the library of GNU Algol 68 at the first stage, the
runtime of PA/68 from the second on; the POSIX layer of `src/engine/interp.a68`): it reads, writes, sizes and positions
them through the host, so what a read gives, places and sizes (in bytes), one file opened by two names or through a
hard link, a file that never ends (`/dev/zero`), a named pipe written by `fcreate` or by the Report's `open` on the stand
out channel (through at once where a line must go out, and `flush` gives it once), and how many descriptors a program
may hold open are the system's, as on the compiled engines. Until X151 a file was a book of characters for each path
as it was written, read whole at the open and written at the close: two names of one file were two books, `/dev/zero`
was read until the memory ended, and `flush` wrote the whole book into the pipe again. It keeps of a descriptor what
the system layer keeps of it, the finished lines and the line being written, and gives them to the host on the same
events (below), so that `backspace` steps back in the line; which file a descriptor is (its device and inode), how it
may be used and whether it is a terminal it asks through `HOSTTEXT` (`descriptor_key`, `descriptor_access`,
`descriptor_terminal`: `fstat`, `fcntl` and `isatty` in `src/sysio/wholefile.c`, the system layer in the PA/68
variant). Its reads of a pipe, a named pipe or a terminal are plain calls of its host and hold the other constituents
of a parallel clause, as its read of the standard input does; at the first stage they read a byte a system call (the
library's way).

The rules of X76 and MC28 hold for every descriptor on every engine: what the program wrote is there before it reads,
sizes or positions the same file through any descriptor, the standard output's file included (its line had no identity
until X151, so a read of that file through another descriptor missed what was printed), and a program never waits
with a finished line held (an open by name, a read of the system, a C function, the standard error see none). A read of
the standard input's file by its name (`/dev/stdin`) is a read of the standard input: the unfinished line of the
standard output, a prompt, is written out first. `tests/run/files_anew.a68`, `files_flags.a68`, `files_devices.a68`;
`tests/native/reader_test.c` drives the reader against the layer alone (a line longer than the caller's room and then
a call of another count, characters whose bytes come in two writes, bytes that are no UTF-8, a pipe where the caller
may not wait, two descriptors of one named pipe, a write before the window and one into it, a seek before the start, the
modes of `fopen` with permissions, a number reused behind the layer's back); `tests/tools/pipes-check.py` (in
`check-writes`, and for the interpreter that PA/68 built in `check-fp-stage1`) is a program's peer on every engine: it
writes lines into a named pipe or into the standard input given by its name and waits for the answers; two
constituents read one named pipe by lines and by characters while a third writes it (twelve runs at 1, 4 and 128
workers on both compiled engines); a prompt before `/dev/stdin`; the standard output's file read through another
descriptor; bytes that are no UTF-8 by every way of reading against Python's decoder; named pipes written by `fcreate`
and by the Report.

A line that a stream fetches was "made three times" (X77: the bytes, the characters, the line held). The bytes are the
reader's window now. The characters are the hole's string and its cell, which `pa68_have_line` dereferences (a copy the
count did not have) and copies into the line it holds: of the 680 bytes a line of 42 characters leaves behind when it
is read by `get`, 426 are the fetch's. A hole that reads into the row of the line would leave none of them, but it is a
new hole in three engines for little time: the fetch through the GNU layer's `fgets` alone takes 100 ns natively of the
1.7 µs a line read by `get` takes; and holding the hole's name instead of its value, the change the prelude alone could
make, saves 213 bytes a line and makes the read 5 to 8 % slower natively (a copy by elements where an assignation copies
the row at once). Left, with these numbers (X151).

## Straightening (RR 10.3.2.3)

Straightening is a coercion: in a strong position requiring a row of a transput union
(`[] SIMPLOUT`, `[] SIMPLIN`, or those unions with `FORMAT`), a row, a structure, or a name
referring to one is straightened into its elements (coercion step `straighten`, IR
`straighten`/`splice`). A display element that straightens becomes a row spliced into the
list. The C backend generates a count/fill helper per (value mode, union) pair.

## Formats (RR 10.3.4, 10.3.5)

The Report represents a format as a tree of pieces and says an implementer may store it
otherwise (10.3.4.1.2); the field selectors of `FORMAT` are hidden so that programs cannot
break it open. PA/68 keeps `FORMAT` as a structure in the mode table whose three field tags
cannot be written (`$text`, `$ints`, `$formats`):

1. the format text in canonical form: blanks and comments removed, a dynamic replicator
   written as the letter `n`, a width specification `g(k)` naming only the number `k` of its
   units, a format pattern as `f`. The lexer builds this text while scanning `$ ... $` and
   interns it on the closing token; the parser stores it on the format node;
2. the routines of the dynamic replicators and width specifications, in textual order
   (`[] PROC INT`);
3. the routines of the format patterns, in textual order (`[] PROC FORMAT`).

The lowering turns a format text into a structure display: the text constant, and one
parameterless routine (`rk fmt unit`) per unit, closing over the environ of the format text
(RR 10.3.4.1.2.c). These closures are created primal: a format kept beyond the environ of
its replicators is reported by the static scope check (the format node depends on every
identifier its units apply), not at run time.

The library reads the canonical text where a picture is taken (`pa68 next picture`, the
Report's `get next picture`), a picture without a routine only the first time it is met in
its text (since X127, "What a value written costs"): replicated collections are entered, repeated and left with
a small stack, their first insertion performed on entry and their second appended to the
insertion of their last picture, exactly as the Report's `extra` insertion. A picture is
taken before it is staticized (since X130, "A routine of a picture that transputs under its
format"), and then staticized: its replicators are called in textual order and its frames and
insertions are recorded (`Pa68Picture`: in rows that stay, the characters of its literals in
one store; "What a value written costs"). Output edits a value into the string a pattern
controls (`pa68 edit`, RR 10.3.5.1.a) and writes it under the frames (`pa68 edit string`,
10.3.5.1.b); input reads the string the frames control (`pa68 indit string`, 10.3.5.2.b) and
converts it with the Report's `string to L int` and `string to L real`. Choice, general and
format patterns follow 10.3.4.8 to 10.3.4.10. A format pattern pushes its format onto the
file's format stack; when it is exhausted the insertion of the invoking picture is performed.

Two rules go beyond the Report's model text, which performs a picture only when a value
takes it:

* after the last value of a `putf`/`getf` call, the pictures without a pattern that follow
  are performed at once, and a picture with a pattern that stops this flush is kept for the
  next value, which staticizes it (X214: below). `printf (($"hello" l$))` writes, as every program expects; an exhausted format
  is left for the next value, so `on format end` fires when the Report says;
* a format that has no picture with a pattern for a value is repeated once and then reported
  (`the format has no picture for a value`), where the Report's model would loop forever.
  That holds also for a format with no picture at all, as one whose only collection is
  repeated no times (X64: the search for a picture did not end there).

The routines of a format stand in the order of its text, and the text is read with two
cursors into them, one for the replicators and width specifications, one for the format
patterns. In the Report every frame holds its own routine (10.3.5.a), so two things have to
be done that its model has for nothing. A collection that is repeated no times is not read:
its routines are passed over, none is called (`pa68_pass_over`). And a format pattern takes
its format from the routines of the format it stands in: a picture keeps the state it was
read in, since that format is left before its last picture is elaborated (until X64 a format
pattern that ended the format of a format pattern took the format of the pattern that had
invoked its own: itself again, for ever).

### The text of a format is checked when the program is compiled

The text of a format is checked against the syntax of RR 10.3.4 where the parser has read it
(X65; `check_format` in `src/syntax/parser.a68`). Until then it was taken as it was written,
and what the syntax does not allow was met when the format was read: as a failure, as
another picture, as a search without an end, or not at all. The first mistake of a text is
said where it stands, with its rule:

| code | what is refused | for example |
|---|---|---|
| `E-SYN-46` | two patterns in one picture; a picture or a collection behind another without a comma (10.3.4.1.1.a to c) | `$ d x b $`, `$ 2 (d) d $` |
| `E-SYN-47` | a literal behind a literal without a replicator (10.3.4.1.1.i) | `$ "ab" "cd" $`, which was written as `ab"cd`: write `$ "ab" 1"cd" $` |
| `E-SYN-48` | how a frame is formed (10.3.4.1.1.g to l): the replicator behind the suppression; a replicator before a sign, point, exponent, complex or boolean frame; a sign, boolean or radix frame suppressed, or a zero frame of a sign mould; a radix that is not 2, 4, 8 or 16; a replicator or a suppression before nothing; a letter that is no marker | `$ s3d $`, `$ 2+d $`, `$ sz+d $`, `$ 3r4d $`, `$ d s $`, `$ w $` |
| `E-SYN-49` | the moulds of a pattern (10.3.4.2.1 to 10.3.4.7.1): no digit frames where they are wanted; a point frame without digit frames, or a second one; an exponent that is no integral pattern; a part of a complex pattern that is no real pattern | `$ 3z+ $`, `$ . $`, `$ d.d.d $`, `$ d.de+d.d $`, `$ 2d i 2d $` |
| `E-SYN-50` | choice, format and general patterns and dynamic replicators (10.3.4.8.1 to 10.3.4.10.1, 10.3.4.1.1.h): an alternative that is no literal; a boolean choice of other than two; `c` without alternatives; `f` without its clause; more than three widths; more than one clause | `$ c ("a", x) $`, `$ b ("a") $`, `$ g (1, 2, 3, 4) $` |

What the letter of the syntax allows is taken, also where it may surprise: a picture may be
empty (both of its parts are options, c and d: `$ , , l $`, `$ 2 () $`), a collection needs
no replicator (`$ (d, x) $`), an insertion may stand before any frame, a sign frame
included (`$ +d "e" e "+" +d $`); the alternatives of a choice pattern are literals, not
insertions (10.3.4.8.1.c).
The parentheses of a text are paired by the pass before (`E-SYN-3`), a character that is
none of a format is the lexer's (`E-LEX-107`), and a text with a mistake in one of its
clauses is not checked: none of these is said twice.

Algol 68 Genie, which checks formats too, was the second opinion: of 9000 texts, right ones
with one to three random edits, both take 3490 and both refuse 4473. The 472 that PA/68
alone refuses are each refused by a rule of the table (Genie reads pictures without commas
between them, literals side by side, alignments among the alternatives of a choice, a
radix of 83 and a point frame without digits). The 565 that Genie alone refuses are 558
with an empty picture, 5 whose mistake is one of modes (a format where a replicator wants
an integer: the coercer's) and 2 with an insertion before a sign frame.

The reader of the prelude keeps its own test, the failure `a character of the format begins
no picture`, for a text on which it and the checker should not agree: 1649 generated texts
that the checker takes were read by the native engine to their end or to a failure of the
program's own (a value that does not fit, a backspace at the start of a line), none to that
one. `tests/syntax/format.a68` has what is taken, with the forms of every rule,
`tests/syntax/format_bad.a68` what is refused, `tests/transput/fail_format_text.a68` a
refusal on every engine; `tests/transput/format_routines.a68`, `fail_format_no_picture.a68`.

### A format given while another is read (RR 10.3.5.b, j, k)

A format that is associated with a file is a new one: the Report makes a new name for it
and a new place in it (10.3.5.k). Whoever is in the middle of the format before goes on with
what it holds, and the next picture is of the new format. A routine of the program can do
this while a format is read: an event routine that writes a page head with `putf`, or the
clause of a replicator that prints under a format of its own. What the Report's routines
give then, the reader of the prelude gives since X66:

* A picture that has been taken is finished: its frames and its insertion, with the second
  insertions of the collections it ends and, in the format of a format pattern, the
  insertion of that pattern's picture. What followed it in the old format is not met.
* Where the first insertion of a collection is being performed and an event routine gives
  the file another format, the collection is not entered: the old format is left there.
  (Until X66 it was entered in the new one, which ended in `a collection of the format is
  not closed`: 2 of 600 generated programs, a page end inside a collection.)
* Where a routine that is called while a collection is entered gives the file another
  format (a replicator of the first insertion, the collection's own, and for a collection
  of no times one of its second insertion), the Report calls `undefined` (10.3.5.b): the
  failure `a routine of a collection has given the file another format`.

The states a format is read in are used again from one format to the next ("What a value
written costs"). A state from which a picture is being staticized is marked, and a format
that is associated meanwhile gets states of its own; the reader keeps the ones it holds.

A collection's replicator is called before its first insertion is performed, as 10.3.5.b
has it (the insertion is staticized and the replicator called, then the insertion is put),
and for a collection of no times the second insertion is staticized before that too. A
replicator that writes was seen behind the first insertion until X66:
`printf (($ "[" n (noisy) (d) "]" l $, 1, 2))` with `PROC noisy = INT: (print ("~"); 2)`
writes `~[12]`, where it wrote `[~12]`.

`tests/transput/format_given.a68` (nine cases, their outputs worked out from the Report's
routines), `fail_format_given.a68`, `fail_format_given_none.a68`,
`fail_format_given_behind.a68`.

### A routine of a picture that transputs under its format (RR 10.3.5.b, X130)

The Report's `get next picture` moves the format past a picture, and past the ends of the
collections the picture closes (appending their second insertions to its insertion), and
yields the picture; `putf` and `getf` staticize it after that, which calls its replicators
(10.3.5.1.a, 10.3.5.2.a). So a routine of a picture that transputs under the same format,
giving the file none, takes the next picture of the format, and so does the next value
behind a jump out of such a routine. The reader of the prelude staticized a picture while
it read it and moved on at its end until X130: such a routine met the picture it was called
from, with the routines counted on, and failed with `a format lacks the routine of a
replicator` (or called the wrong ones, where the format had more).

Since X130 a picture is *taken* first: a dry reading, the same scanner with the routines
counted and not called (`Pa68Reading`), finds where the picture ends and what it holds; the
cursor moves past it, the collections it ends are passed (their second insertions read dry,
noted with the picture as `extras`), and a format of a format pattern that it exhausts
gives its level back. Only where a routine stands in what was taken is the picture
staticized again from it, its routines called in the order of the text, the picture's own
before those of the second insertions (`pa68_staticize`); a picture without one is what the
dry reading made. An insertion that stands alone (a collection's second insertion where its
list ends behind no picture, or behind a collection repeated no times) is taken the same
way (`pa68_take_insertion`). The states read from are busy while their routines run, and a
format pattern reached meanwhile pushes its format into a new state rather than into one a
picture is being staticized from (a routine of the last picture of a format pattern's format
that transputs under the same format meets that pattern again).

While the first insertion and the replicator of a collection are staticized the Report's
`forp` is `skip`: whether the collection is entered is not known yet. A transput under the
same format there is undefined, also the next value behind a jump out of such a routine:
`a routine of a collection transputs under its format, or was left by a jump` (it re-read
the collection with the routines counted on).

The pictures that a flush takes ahead are used in the order they were taken. A picture a flush
takes ahead is taken dry and staticized when the next value takes it, its routines called then, as
the Report staticizes a picture where `putf` or `getf` has a value for it (RR 10.3.5.1.a, spread 099;
X214: until then they were called at the end of the call that took it). Nothing begins a format in
the states it was read from before then (the flush ends behind it, the next value takes it first, an
association gives it back), so it holds no state busy; an association gives the pictures taken ahead
back with their routines never called. A routine of such a picture that transputs under the same format takes the pictures behind
it, and the flush of its own call takes one ahead in turn.
So the pictures taken ahead are a row of the file's formatting record, the next to be used on top:
the outer flush keeps its picture on top of what its routines took (it was taken first), a value
takes the one on top, an association gives them all back. Until the review of the series the file
had one place for it, and the outer flush wrote its picture over the one taken meanwhile, whose
routines had run and which the cursor had passed: values went under the wrong pictures
(`tests/transput/format_ahead.a68`, six cases).

Of a choice pattern only the chosen literal is staticized (RR 10.3.5.1.a: the literal of the
value; 10.3.5.2.a: on input the literals in turn until one is found on the line). A literal whose
replicator is a routine is kept with its place in the text and its first routine, and staticized
where it is chosen, its routines called then, from a state of the picture's own (the text and the
routines as they were when the picture was taken: a format begun later in the same state writes its
rows in place); a literal without one stays in the picture's store. Until then every literal's
replicators were called with the picture. The picture's own insertion, with the second insertions
of the collections the picture ends, is staticized behind the chosen literal, as the Report has it
(RR 10.3.5.1.a, 10.3.5.2.a, spreads 100, 102), from a frozen state of the one the picture was read
from (X214: until then with the picture, before the value; `pa68_waits`, `pa68_rest_of`). A picture
whose own insertion has a routine pays the frozen state, three blocks (200 000 pictures
`$ c ("a", "b") n (k) ";" l $` written: 0.52 s where 0.45 s); one without routines is kept as
before and pays nothing. What it costs: a value under a choice picture whose literals have routines a third more
natively, half again through C, than when every literal was staticized with the picture (a state of
the picture's own is made for every value; 200000 values 0.46 s for 0.35, through C 0.32 for 0.20,
build/validation/x127/r3/bench/table.txt); other pictures nothing.
`tests/transput/format_choice_routines.a68` (seven cases: the trace of the routines, a
choice taken ahead, a boolean choice, reading, a format given to the file by an event routine
before the literal is chosen, a literal's routine that gives the file another book, on output and
on input).

The insertion behind the picture of a format pattern is staticized with the picture that ends the
pattern's format: the Report's `get next picture` appends it to that picture (its `extra`, RR
10.3.5.b, spread 097) and `putf` staticizes it with it, behind the pattern's routine (10.3.5.j `do
fpattern`) and the pictures of the pattern's format. It waits in the file's formatting record, kept
for the depth of the pattern's format, read from a frozen state of the one the pattern stands in.
The second insertions of the collections the pattern's picture ends wait with it, behind it: the
Report's `putf` empties the insertion of a format pattern's picture (10.3.5.1.a), which would lose
them, and PA/68 performs them there as before. Until X214 both were staticized when the pattern
was taken, before the pattern's routine was called (`tests/transput/format_rest.a68`: the format
pattern, a collection it ends, a choice, reading, a picture taken ahead).

What it costs, natively
(the least of five runs, two tables): a value under a picture without a routine 0 to 11 % more
with X130 alone, one under a picture with a routine 16 to 27 %, as such a picture is read twice;
X127 takes the first back and most of the second.

`tests/transput/format_cursor.a68` (ten cases: the replicator of a frame, a jump out of it,
the second insertion of a collection a picture ends and of one whose list ends behind no
picture, a width specification, a literal of a choice pattern, the insertion of a format
pattern, the picture that ends a format pattern's format, a format pattern reached again,
reading; the outputs worked out from the Report's routines, Algol 68 Genie fails on them),
`fail_format_head.a68`, `fail_format_head_jump.a68`.

The states of a file's format and the picture taken ahead are a record of their own since
X130 (`Pa68Formatting`, at the file's place in `pa68_formattings`; the depth, the generation
and the restarts stay in the file's record). The record of a file is a parameter of every
transput routine, and the native compiler writes for every mode a descriptor whose name is
the mode's canonical spelling, which has no names: a structure is spelled with all its
fields, a name of one likewise. With the states and the picture in the file's record, the
mode of every transput routine spelled them, twice once a picture names its state; the native compilation of a program of one line asked 1.9 % more a
kibibyte of its text than before X130 (the spelling of the modes took 47 MB of its 434), and
would have asked 11.6 % more with X127's texts. With the record of its own, the 54 modes that
hold a file's record are spelled in 978 characters each (1866 before X130), and the compilation
asks 3.6 % less a kibibyte than before X130 (the spelling 25 MB).
A mode of the prelude that names a structure of many fields is paid for by every mode that
holds it, in every compilation (`tests/tools/toolcost-check.py` bounds what a compilation
asks for).

### The digits of pictures

The picture editor takes the digits of a real from `fixed` (RR 10.3.2.1.c, exact decimal conversion, D37) instead of
the Report's own text for `subfixed`, which adds half a unit in binary before taking digits and so printed `2.6675`
as `2.668` under `$zd.3d$` where `fixed` prints `2.667` (the binary64 value lies below the tie). A true tie, such as
`2.25` under `d.1d`, rounds away from zero in both (`fixed`'s rule); formatted and formatless output of one value
agree digit for digit (`tests/transput/fmtround.a68`).

Under a picture with an exponent frame the Report standardizes the number first (`standardize`, RR 10.3.2.1.g):
it is multiplied by ten or by a tenth until it has the picture's digits before the point, and every such
multiplication rounds in the number's own arithmetic. `1.0e-300` under `+d.16de+3d` came out as
`+9.9999999999999929e-301` that way, the largest real as a number beyond it that could not be read back, and an
infinity was scaled for ever. The editor takes the digits and the power of ten from `float` instead (RR
10.3.2.1.d, on the exact decimal expansion of the value, D37): the digits before and behind the point are those of
the value, rounded once, a tie away from zero, and a rounding that carries into a new digit takes one power of ten
more, as the Report's text has it. So what is written under seventeen significant digits is read back as the
same `REAL`. Each size has the digits of its own value (a `SHORT REAL` those of its 24 bits). A value that is no
number (an infinity, a result that is undefined: they arise only where the check of real results is off) has no
digits under any picture: a value error (`on value error`).
`tests/run/expframe.a68`, `expframe_nonfinite.a68`; `tests/tools/realwrite-check.py` (in `make check-lib`) writes
some three thousand numbers an engine under pictures of every length and compares with the digits of the exact
value, worked out in rational arithmetic: values over the whole range, exact ties of the picture and their
neighbours, nines that carry. The same check writes numbers by `fixed` and by `float` with as many digits as the
value has (a thousand behind the point for a `REAL`, sixteen thousand for a `LONG REAL`) and a few more or fewer,
and in any width, with any number of places and any width of the exponent, too small as often as not: against the
text of RR 10.3.2.1.b to g worked out in rational arithmetic.

Formatless input of reals reads its digits with the brief conditional
(`tests/transput/readreal.a68`, with `readreal.in` as standard input: a `FILE.in` beside a test program is fed to it).

### Where Genie differs

Algol 68 Genie is the development oracle; these are deliberate differences, each decided for
the Report's text:

| Case | Report (PA/68) | Genie |
|---|---|---|
| `$+zd.11d$` with 3.14159 | `+ 3.14159000000` (the sign mould is `+` alone, the zero of the integral mould becomes a space, RR 10.3.4.1.1.jj) | ` +3.14159000000` |
| `$zd"-"zd"-19"2d$` with 180168 | `18- 1-1968` (the Report's own example) | `18-01-1968` |
| complex marker on output | `I`, behind a blank without a format (RR 10.3.3.1.cc: `+1.5e +0 I-2.5e +0`); also accepted on input, with `i` | `i`, and no mark without a format |
| `$3z+.d$` with 0.25 | `   +.3` (the sign is shifted across the suppressed zeroes, 10.3.4.1.1.jj) | `   .3` |
| a new format from `on format end` | taken, as 10.3.4.1.1.gg describes | run-time error |

Genie stops with an error when a value finds no pattern in two passes; PA/68 does the same.
`tests/tools/a68g-diff.py` runs programs through both and shows the differences (Genie's
`int width` is 11, PA/68's 19, so formatless integers differ in width).

## Binary transput (RR 10.3.6)

`put bin`, `get bin`, `write bin` and `read bin` (`rt/prelude/binary.a68`) store a value as
characters of the book, as the Report models it: an integral or bits value as the bytes of its
two's complement pattern in its own size (1, 2, 4, 8 or 16, least significant first), a real as
the bytes of its format (FP4 and FP8 in one byte, binary32 in 4, binary64 in 8, the x87 format
in 16 with the upper six zero; every image computed in PA/68 by exact scaling with powers of
two, so no engine hole is needed), a boolean as 1, a character as the 4 bytes of its code
point, a row of characters as 4 per element, a complex number as two reals of its size
(`tests/transput/binsizes.a68`). No count precedes a row: the name read into decides the
number, as RR 10.3.6 says of `ref [] char` and `ref string`. Output streams write these
characters as they write text (UTF-8, a character 10 as a line end), and input streams give a
line end back as the character 10, so such files are PA/68's own. Binary transput is possible
on memory books and on files opened by name, not on stand in or stand out. `stand back` is
the Report's scratch book (readable, writable, random access, binary), which `write bin` and
`read bin` use; standard error is reached through the POSIX holes.

## Events beyond the Report (decision D32, catalogue)

The Report's installers (`on logical file end`, `on physical file end`, `on page end`, `on
line end`, `on format end`, `on value error`, `on char error`) cover a book's layout. Modern
platforms raise conditions the Report never saw. The catalogue below is the plan; none exists
yet, and each arrives with the file-system work of WP R3 and the event registry of assessment
A-2 (`spec/assessments.md`).

| Installer | Fires when | Handler yields |
|---|---|---|
| `on open error (f, PROC (REF FILE, INT) BOOL)` | `open`/`establish`/`create` fails with an operating-system error (the second argument) | TRUE: the call yields 0 and the file stays closed for a retry; FALSE: the call yields the Report's non-zero result |
| `on read error (f, PROC (REF FILE, INT) BOOL)`, `on write error (…)` | an operating-system error during transput (EIO, EPIPE, disk full) | TRUE: the operation is retried; FALSE: transput error failure |
| `on interrupt (PROC BOOL)` | the process receives SIGINT or SIGTERM | TRUE: continue; FALSE: terminate with the failure outcome `interrupted` |
| `on resize (PROC (INT, INT) VOID)` | the terminal of standard output changes size | — |
| `on timer (REAL seconds, PROC VOID)` | the interval elapses (repeating until removed) | — |
| `on child exit (PROC (INT, INT) VOID)` | a child process started by the foreign interface ends | — |

Handlers run on the task that installed them at its next cancellation point (Foundation
§8.1); a handler may `UP` a semaphore, which is what makes waiting outside a parallel clause
meaningful (assessment A-2).

## Not yet implemented

`BYTES` needs no transput text of its own: `L BYTES` is the structure of RR 10.2.2.h, so a
value is straightened to its row of `L bytes width` characters and a name to the name of that
row (RR 10.3.2.3). Formatless, formatted and binary transput then treat it as a string of that
length: `print` writes every character of the row, the null characters of a short packed text
included, a string pattern of `L bytes width` frames edits it, and `read` fills the row
(`tests/transput/bytes.a68`). In a transput list the coercion is the straightening, never the
widening of RR 6.5.1.d first: the widened row would be taken apart character by character.
