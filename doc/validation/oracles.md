# Oracles and corpora

What the engines are compared with, beside each other. The targets are in [Validation](../validation.md).

## Other implementations

| Oracle | What it judges | Where it comes from |
|---|---|---|
| Algol 68 Genie (`a68g`) | programs of the Report's language | `contrib/download_prerequisites` |
| GNU Algol 68 (`ga68`) | programs without the Report's transput | the bootstrap compiler |
| MPFR | elementary functions | `make check-math` |
| Python | reading and writing reals, UTF-8, character classes | the check tools |

### Where Genie differs

[Where Algol 68 Genie differs](../transput/formats.md#where-algol-68-genie-differs) lists the known differences in transput.

### Where GNU Algol 68 differs

- Its `INT` has 32 bits, and its `REAL` is binary32.
- It has no transput of the Report. Programs for it write with `puts`.
- It makes a routine text that a routine yields a nested function on its maker's stack. Generated programs avoid that.

### Reading a disagreement

1. If two engines of PA/68 disagree, one of them is wrong. The reference interpreter is the authority, unless it is
   wrong against the Report.
2. If an oracle disagrees, the Report is read first, and then the list of known differences.
3. What is left is a defect on one side. One of theirs is reported to them.

## The corpora

The prerequisite cache has the test programs of GCC's Algol 68 and of MCTS. They run on every engine, and those that
must be refused are refused.

No program of a corpus is part of the repository. The allow lists say with a reason which of them are not judged.

## The MC ALGOL 68 Test Set

### What it is

D. Grune's Revised MC ALGOL 68 Test Set (Mathematisch Centrum, 1979) is one file of programs for every part of the
language, legal ones and wrong ones. It is available through <https://www.algol68.org>.

### Where it lies

The file is not in the repository, and nothing of its text is. `make check-mcts` looks for it beside the prerequisite
cache, or where `MCTS_SET=FILE` says. Without the file it checks nothing.

### How it runs

`tests/tools/mcts-check.py` writes the programs into the build directory in upper stropping. Each runs in a directory of
its own, on the reference interpreter and on both compiled engines. `MCTS_ENGINES=` names more.

### The table of outcomes

`tests/mcts/expect.txt` has a line for each program:

| Part | Content |
|---|---|
| the outcome | `run`, `refuse` for a compile-time error, `fail` with the class of the failure, or `skip` |
| the hash of the output | after somebody has compared the output with what the program says of itself |
| `!` before a hash | the output is judged wrong, and the note says why |
| `known:` | an engine that does otherwise |

### A `known:` mark

It is an open defect or a limit of one engine. The check passes while the engine does what the mark says, and reports
the mark when it no longer does. So the table shrinks as defects are corrected.

### Who judged

The outcomes come from reading every program against the Report. Genie is a second opinion that decides nothing
(`--genie`).
