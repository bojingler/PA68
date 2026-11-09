# pa68i: the interactive engine

`pa68i` reads a session of inputs from standard input and runs them on the reference interpreter, keeping every
declaration for the inputs that follow (WP X6, `plan/x6_design.md`).

    $ build/stage0/pa68i --prelude rt/prelude/standard.a68 --gnu --prelude rt/prelude/ga68compat.a68
    > INT x := 3
    > x + 4
             +7
    > PROC f = (INT n) INT: n * x
    > f (5)
            +15

## How an input is treated

- An input is read until its brackets balance (`BEGIN`/`END`, `IF`/`FI`, `CASE`/`ESAC`, `DO`/`OD`, `(`/`)`,
  `[`/`]`); the continuation prompt is `. `. Blank inputs are ignored.
- Each accepted input is the body of a module of the session (`MODULE Session k = DEF input; SKIP FED`); the
  whole session, preludes first, is analysed again for every input, so modes, identifications and the effects
  checks are exact, and the interpreter runs the new module with the frames of the earlier modules kept.
  Declarations therefore persist; statements run once.
- An input that is one unit of a mode with a value, other than an assignation, is shown through `print`
  (`x + 4`, `f (5)`, `r`, `(x > 5 | "big" | "small")`); a value that `print` cannot show (a routine, a name of a
  structure) shows its mode instead (`: PROC (INT) INT`).
- Diagnostics are reported with the unit `input k` and the input's own line and column; an input with
  diagnostics, or whose elaboration fails, is dropped from the session, and the session continues (the side
  effects it had on earlier declarations before failing remain, as in any interactive system).

## Options

`--prelude F` (repeatable), `--gnu`, `--supper`, `--check=LIST` as for `pa68run`; `--prompt=TEXT` and
`--more=TEXT` set the two prompts (`> ` and `. `).

## Limits of this first version

The analysis of the standard prelude is repeated for every input (about a second per input); the files an input
opens are closed when the input ends; the JIT (compiled inputs loaded into the process, `plan/x6_design.md`,
X6b) is not there yet. `make check-repl` runs the transcripts of `tests/repl/*.in` against their `.out` files.
