# Skills for Claude sessions that work with PA/68

`pa68/` is a skill for Claude Code: what a session needs to write, review and run ALGOL 68 programs and tools with
PA/68. A session loads it by its description when it works on `.a68` or `.a68.md` files, or when asked (`/pa68`).

To import it, copy the directory:

```sh fragment
cp -r skills/pa68 ~/.claude/skills/            # for every project of the user
cp -r skills/pa68 PROJECT/.claude/skills/      # for one project, shared with whoever works on it
cp -r DIR/share/pa68/skills/pa68 ~/.claude/skills/   # from an installation (make install PREFIX=DIR)
```

What it covers: `SKILL.md` is the core (compiling and running, the command line of a program, where the language
and the tools are written down, the diagnostics, what PA/68 fixes where the Report leaves a choice, the house
style, the Report's idioms, the traps, what costs time and storage); `reference/` has a file each for the idioms
with programs, the traps with what PA/68 says, the parallel extensions and pure routines, modules and the library,
calling C, transput with formats, and vector storage with devices. The examples are our own.

`make check-skill` holds the skill to what PA/68 does (`tests/tools/skill-check.py`): every complete program is run
on the reference interpreter and natively and must write the output shown, every text shown as refused must be
refused with the code named, a program shown to fail must fail so, every command line runs as it stands, and the
examples are in the house style (`--explain` lists what every engine said of every block). A fenced block of the skill says what it is in its info string (a block of
another language than these, `text` and `c`, or of none, is refused by the check):

| Info string | The block |
|---|---|
| `algol68 program [FILE] [gnu] [--switch]...` | a complete program, followed by an `output` block with what it writes |
| `algol68 warns CODE ...` | the same, and the compiler warns with `CODE` |
| `algol68 fails CODE ...` | a program that fails at run time with `CODE` (an `output` block may follow) |
| `algol68 refused CODE ...` | a text the compiler refuses with `CODE` |
| `algol68 module FILE` | a module, the file `FILE` beside the later programs and commands of the same Markdown file |
| `algol68 fragment`, `sh fragment` | a piece, shown and not run |
| `sh run` | command lines, run with `$PA68` (the tools), `$PRELUDE` and `$GNU_PRELUDE` set, in a directory with the files the blocks before named (an `output` block may follow) |
