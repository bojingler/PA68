# pa68i: the interactive engine

`pa68i` reads a session of inputs from standard input and runs them on the reference interpreter, keeping every
declaration for the inputs that follow (WP X6, `plan/x6_design.md`).

    $ build/stage0/pa68i --gnu
    > INT x := 3
    > x + 4
             +7
    > PROC f = (INT n) INT: n * x
    > f (5)
            +15

## How an input is treated

- An input is read until its brackets balance (`BEGIN`/`END`, `IF`/`FI`, `CASE`/`ESAC`, `DO`/`OD`, `(`/`)`,
  `[`/`]`) and no comment, pragmat or format text is left open at the end of its last line; the continuation prompt
  is `. `. Blank inputs and inputs of comments alone are passed over, unless the lexer finds an error in them (a
  malformed UTF-8 sequence in the comment, X219): such an input fails with its diagnostics as any other input whose
  reading has an error. A line is read as a text is (a malformed byte does not take the newline behind it into its
  sequence, at the bootstrap stage either). An input of pragmats alone is read as if a
  `SKIP` stood behind them: `PR check no-overflow PR` on a line of its own does what it does in front of a unit. The
  last input is run also where the standard input ends without a newline; an input that the end of the standard
  input leaves unfinished (a bracket, a comment, a pragmat or a format text open) is told in one line and not run.
- Each accepted input is the body of a module of the session (`MODULE Session k = DEF input; SKIP FED`); the
  whole session, preludes first, is analysed again for every input, so modes, identifications and the effects
  checks are exact, and the interpreter runs the new module with the frames of the earlier modules kept.
  Declarations therefore persist; statements run once. An input stays as the text that ran: an input shown
  through `print` (below) as `print ((input, newline))` in its module, so that every later compilation numbers
  the instructions of its routines and the nodes behind it as its run did. A future it left pending in a variable
  (of a module given or found, or of an earlier input) then runs on the interpreting engine with the code it was
  made with, and the compiled engine answers the positions and checks of its code by node (X231).
- An input that is one unit of a mode with a value, other than an assignation, is shown through `print`
  (`x + 4`, `f (5)`, `r`, `(x > 5 | "big" | "small")`); a value that `print` cannot show (a routine, a name of a
  structure) shows its mode instead (`: PROC (INT) INT`).
  Whether an input is one unit is decided with the session's declarations: an input that begins with an operator
  or a mode which an earlier input declared (`TWICE 21`, `Wide (LONG 7) * LONG 3`) is shown like any other. An
  access clause or a closed clause is shown by what its enclosed clause yields (`ACCESS M (whole (UPB LOC R, 0))`;
  a routine by its mode, `ACCESS M (twice)` and `(sp)` as `: PROC (INT) INT`; X184); an assignation there is shown
  as one standing alone is, not at all (`(x := 6)`).
- Every input is a range of its own inside the earlier ones', so an operator that an input declares hides a firmly
  related one of an earlier input (RR 7.2.1.a), also through a constituent of a union (X219): after `OP ? = (UNION
  (INT, BOOL) u) INT` in one input and `OP ? = (UNION (INT, CHAR) u) INT` in a later one, `? TRUE` is `E-MODE-127`.
- An input is read as PA/68 text in upper stropping, as the session compiles it, whatever the dialect switches say
  (`--gnu`: `MRow` is one bold word and `PRow` no pragmat in an input); they apply to the program unit, a FILE.
- The checks (`--check=LIST`, `PR check LIST PR`; `doc/options.md`) hold from the input that sets them on, and an
  operation takes the checks in force where its text stands: a routine, an operator or a module that an earlier
  input declared or brought keeps that input's checks where a later input applies it, and so does a plain bound of a
  mode an earlier input declared, whose code is made where a later input applies the mode. So
  `PROC sh = (LONG INT x) INT: SHORTEN x`, then `PR check no-overflow PR`, then `sh (LENG max_int + LONG 1)` fails
  in `sh`, on both engines (X183). The preludes (the standard environment, the modules given and those found for
  them) are one compilation: they take the command line's checks with their own pragmats applied, and the inputs
  begin with the checks that result. The compiled engine compiles every input once; its emitter decides an
  operation's inline checks by the unit its node lies in, and the runtime's helpers ask the checks of the code that
  calls them by its node. The interpreting engine, which runs the whole session again, is given the checks of every
  unit and takes those of the unit the failing operation's node lies in. The reference interpreter checks the bounds
  always.
- Diagnostics are reported with the unit `input k` and the input's own line and column; an input with
  diagnostics is dropped from the session, and the session continues.
- A session's stacks are fixed when it starts (X210, D117): from `PA68_MAIN_STACK` and `PA68_TASK_STACK` in its
  environment and the stack pragmats of the units it compiles before its first input (the standard environment, the
  modules given with `--prelude` and those found for them). The compiled engine runs every input on a main stack of
  that size where one is asked for (else on its own stack, as before), the interpreting engine raises its depth of
  calls by it; a stack pragmat in an input, or in a module first found for one, is passed over with `W-stack`.
- An input whose stack ends fails as any input does, on both engines, and the session goes on (X203b; before, the
  compiled engine ended the whole session). On the compiled engine the session ends instead where the end comes
  inside the runtime or a C function more than 16 KiB below the routine that called it (`doc/native.md`, "Where a
  stack ends in a task").
- An input is accepted where it runs to its end. One whose elaboration fails, or that a `GOTO stop` or a `GOTO fin`
  ends (they end only their input, D70; a stop or a fin is no failure, and nothing is said), is dropped too, and the
  next input takes its number; what it did before it ended remains, as in any interactive system (X184). A value it
  stored into an earlier declaration keeps working: a routine, a routine of an operator it declared, a format, an
  event routine, a routine of a module found for it, with the code, the frame and the checks of the dropped input
  (a value of it that it had not elaborated yet is `F-undefined-value` where it is applied, D80; a jump to a label
  of its prelude, wherever the label stands there, is `F-scope`, as for an accepted input whose prelude is done).
  Nothing sees what the dropped input
  declares (identifiers, modes, operators, priorities, labels), and the checks it switched end with it: the session
  goes on with the checks it had before. Both engines keep such an input as a *dropped* unit of the session (a unit
  kind of the link) where its own module began: it stands where it stood in every later compilation, as the text
  that ran (shown through print where it ran so), so its routines keep their numbers and the inputs behind it get
  node numbers of their own, by which the compiled engine's checks and positions are asked. An input that ends
  before its own module begins (in a module found for it) is thrown away.
- One rule for the modules found for an input (X222): a module whose elaboration completed stays as the session's,
  whatever becomes of the input (accepted, kept as dropped, or thrown away): the next inputs see it, do not find or
  elaborate it again, and the end revokes it. A module whose elaboration did not complete (a failure, a stop or a fin
  in its prelude) has not been elaborated for the session: it stays where it stood as a dropped unit of its own,
  which nothing sees (what it stored into an earlier declaration keeps working, with its code, its frame, its
  positions and its checks; a jump back into its prelude is `F-scope`), the end elaborates no postlude of it, and the
  next input that accesses the module finds its file again and elaborates it again. So a session holds one copy of a
  module however often inputs fail, and a dropped copy for every failure of the module that failed.
- A module the session keeps is the text it elaborated: a later compilation takes it as the session first read it,
  also where its file has changed since or another file of that module comes first on the search path now (X222).
- An input is a declaration or a unit: a `POSTLUDE` in one is refused (`E-MOD-22`; it would be the postlude of the
  module the session makes of the input).
- `posix_exit (n)` (the GNU prelude's, `--gnu`) is the exit of the process, whose status it chooses
  (`spec/observability.md` O-3.4): it ends the session where it is called, with the status n, on both engines, as it
  ends a program (X222). What was written is written out, no input is read behind it, and no module is revoked (a
  program's `posix_exit` elaborates no postlude either); so where a given prelude calls it before the first prompt, an
  input, a module found for one, a routine a C function calls back (the function does not run on), or a postlude at
  the session's end. The status is n modulo 256 on every engine. A `GOTO stop` and a `GOTO fin` end only their input
  (D70), as above.
- The modules given with `--prelude` are elaborated before the first prompt, on both engines; where their elaboration
  does not complete (a failure, a stop or a fin) the session does not begin (status 2). The end of the standard
  input is the session's normal end: it revokes the modules the session elaborated, as a particular program's end
  revokes what it invoked (Companion M 3.4; X184): their postludes are elaborated newest first, each in the environ
  of its elaboration, those given and those found for an input alike (whatever became of the input); a module whose
  elaboration did not complete has none. The last compilation that was accepted says which modules there are (a last
  input refused at compile time revokes them all the same, X222). `GOTO stop`, `GOTO fin` and a failure end only their
  input (D70). At the end, as at a program's end, a `GOTO fin` in a postlude goes on with the postludes left, newest
  first, and a `GOTO stop` ends the revocation (a fin also writes the books left open on the stand back channel, as a
  program's fin does). A postlude that fails at the end is told as an input's failure is, the postludes behind it are
  not elaborated, and the session's status stays 0.
- The libraries that link pragmats name (`PR link "name" PR`, `spec/foreign_interface.md` 7) are loaded before
  anything that names them runs, on both engines (X234): those of the start (the units of the standard environment,
  the modules given with `--prelude` and those found for them) before the first prompt, those of an input or of a
  module found for it before the input runs; from the `-L` directories, then by the system's search. Where a unit of
  the standard environment names a library, the interpreting engine elaborates its start before the first prompt too
  (it elaborates the standard environment alone with the first input otherwise). A library named again is the one
  loaded: what a prelude's calls left in it is there for an input's, and a C function of a library that an earlier
  unit of the session named needs no pragmat of its own. A library that is not found is told in one line and nothing
  that names it runs: one of the start's and the session does not begin ("the preludes failed", status 2), one of
  an input's and the input fails before anything of it runs; it is thrown away with the modules found for it, which
  a later access finds again. Whether the libraries and every C symbol of the session's holes
  are there the system's linker decides before anything of the input is loaded (`doc/foreign.md`): an input it refuses
  fails before anything of it runs, on both engines, and leaves nothing behind. An input that adds no library and
  no hole costs no link. A
  session takes no `-lNAME`: a library is named by its pragmat.
- A durable C callback (`NEST PA68 "callback"`, `spec/foreign_interface.md` 4.4) that an input makes outlives the
  input: C may call it during a later input's call of a C function, inside that call, from a thread of its own or
  from the helper of a call marked `BLOCKING`, on both engines. The interpreting engine, which compiles the session
  again for every input, gives the callback's routine its arguments and C its result in the modes of the input
  that made it, whatever modes the inputs between declared: a later input's mode declarations come before the
  earlier inputs' other modes in the table of its compilation, and the callback names the run whose table
  numbers its mode, as a united value an earlier input left does (X128, X233).

## The compiled mode: `--native` (the JIT, engine E4)

With `--native` the inputs run compiled. The preludes are emitted first (attempt 0, after the libraries their link
pragmats name are loaded, X234); every input is then an *attempt*:
the whole session is analysed as above, but only the new module (and the trivial program unit) is emitted, as
position-independent assembly by the native backend (`doc/native.md`, PIC mode), assembled and linked into a shared
object (`cc -c`, `cc -shared -Wl,-Bsymbolic`), loaded into the running `pa68i` with `dlopen` (`RTLD_GLOBAL`, so the
later objects resolve against it) and entered. The runtime state is the process's: workers, the collector, the files
and the frames of the earlier modules persist across inputs; the modules' LOC storage lives on a data stack of the
session's own, so a host that is itself a PA/68 program keeps its marks apart from it. An input that fails ends at the failure: its object stays
loaded (a routine stored into an earlier declaration before the failure keeps working), the session continues. The
session reads its own lines through the runtime as well (X115: `jit_line` of the module `JIT`, `pa_x_jit_line` in
`rt/c/pa68jit.c`): the runtime reads the standard input for the programs and takes a block ahead from a file or a
pipe, so a program's `read` and the session's next line come from the one reader, and a line is decoded as a
program's string is. The wait for a line is a wait of the pool's, as a call of a C function marked `BLOCKING` is
(X158): a future of an earlier input runs on while the session waits, also when the pool asks for a collection then
(it waited for the next input and stopped every worker). So is the session's own work on an input: the session the
bootstrap compiler builds compiles in code and storage of its own, so it stays out of the pool's count from a line
read to the load of the object it has built; the build of the object (the assembler and the linker) is out of the
count for a session that PA/68 built too. Counted, every collection asked for waited out a compilation, every
worker stopped with it, and futures nothing reached ran on for tens of seconds (`tests/tools/sessionwait-check.py`).
The
objects live in a directory under `$TMPDIR` (`/tmp`) that goes at exit; `PA68I_KEEP=1` keeps it, for `gdb`, which
reads the loaded objects' line tables.

The transcript of a session is the same on both engines (`make check-repl` runs `tests/repl/*.in` on both). An input
on the compiled engine costs the analysis of the session plus the build of its object, about 0.3 s; the preludes'
object at the start about 1.5 s.

## A program as one input: `pa68i [options] FILE`

With a FILE the whole file is one input named after it: no prompts, no value display, and the input's status is the
exit status. `pa68jrun` (`build/stage0/pa68jrun`) is `pa68i --native` in this form, the JIT as an engine of the test
tools: `make check-jit` runs the own tests through it against the goldens of the other engines.

## Options

`--native` (the compiled engine); `--standard F`, `--prelude F` (repeatable), `--gnu`, `--supper`, `--check=LIST` as for `pa68run`
(under `--native` the check set also becomes the shared runtime's, `pa_native_checks`); `--prompt=TEXT` and
`--more=TEXT` set the two prompts (`> ` and `. `).

## Limits of this version

The analysis of the standard prelude is repeated for every input (about half a second); the files an input opens are
closed when the input ends on the interpreter, and stay open on the compiled engine; a failed input's tasks still
running on workers finish on their own. `--opt` is not applied in sessions: the inliner may change the frame layout of
an earlier unit between attempts. The interpreter and the compiled engine read standard input through the same
descriptor, one character at a time, so a program's `read` after the input's lines sees what follows them.
