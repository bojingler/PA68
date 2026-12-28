# Contributing to PA/68

PA/68 is in its Alpha stage (`ROADMAP.md`, "Releases and version numbers"): what a program means and what the tools
accept may still change from one 0.x release to the next, and what comes next is the roadmap's "Next". Reports of
problems, programs that show them, and changes are welcome. This file says how to send them and what a change needs
before it can land.

## Reporting a problem

Open an issue. A report that can be acted on has:

- what the tool answers to `--version` (for example `pa68c --version`), or the commit of the tree you built;
- the program, as small as you can make it while it still shows the problem, written by you (see "Licence" below);
- the command line, the standard input if the program reads one, and which engines show the problem: the reference
  interpreter (`pa68run`), the native compiler (`pa68nc`, `pa68nrun`), the C backend (`pa68cc`, `pa68crun`), the
  session (`pa68i`, `pa68i --native`);
- what happened (the output, the diagnostic with its code, the exit status) and what you expected, with the section of
  the Revised Report or of `spec/` that says so.

`doc/diagnostics.md` explains every diagnostic code and `doc/options.md` every switch. `spec/conformance.md` says what
is implemented and what is not: a construct that it lists as excluded, as optional or as not provided is a known gap.
Questions that are not reports go to the repository's Discussions.

Problems with the highlighting of ALGOL 68 in editors and on GitHub belong to the editor package,
[`language-algol-68`](https://github.com/bojingler/language-algol-68).

## Proposing a change

For anything larger than a correction, open an issue first and say what you want to change and why. What the
language means is fixed by the Foundation Specification and its companions in `spec/`, and the choices made so far
are in `spec/manifest.md`. The maintainer decides on a change that would reopen one of them before it is written.
The roadmap names what is planned, and in which order.

Pull requests go against `main`. `main` is protected:
- a change reaches it through a pull request with an approving review;
- its history is linear, without merge commits;
- nothing is force-pushed to it, and it is not deleted.

Rebase your branch on `main` rather than merging `main` into it.

A commit has a subject line of at most 72 columns that says what changes, a blank line, and then the account:
- what was wrong or missing;
- what the change does;
- how it was verified.

The full story of a change lives in its commit message. `CHANGELOG.md` gets a short entry when the change lands,
which the maintainer writes or adjusts.

## Building and checking

`README.md`, "Building the bootstrap stage", has the requirements and the steps (`contrib/download_prerequisites`,
`make`, `make check`). Build artefacts go to `../build`, or to the directory that `O=DIR` names, never into the tree.

`make check` is the whole check. It covers every pass's goldens, the four engines over the project's own programs and
the corpora, the collector, the parallel runtime, the libraries, generated programs, and the checks of the documents
themselves. It runs many programs side by side, and some of them hold several GiB. On the project's machine (128
processors) it takes about ten minutes. On a smaller machine, run the targets that concern your change
(`make print-checks` lists them all), and say in the pull request which ones you ran.

Before a change lands, the maintainer runs the following on its tree, and again on `main` behind it:
- the whole check;
- both fixpoints of the compiler (`make stage1 check-fixpoint`, `make stage1-c check-fixpoint-c`);
- the generated programs.

## What a change brings with it

- **Tests.** A correction comes with a test that fails without it. A new construct or routine comes with tests of
  what must work and of what must be refused.
  - A run test is `tests/run/NAME.a68`, with its expected standard output in `NAME.out` and its standard error in
    `NAME.diag`. Optionally, `NAME.in` is its standard input and `NAME.flags` its switches.
  - The harness gives the project's own tests the switch `--gnu`, under which a bold word carries no digits.
  - Work the expected output out apart from the engines: by hand, from the Report, or with another implementation
    such as Algol 68 Genie. Then check that every engine gives it:
    `make check-run check-c check-native-run check-jit`.
- **The house style.** Sources are kept in one form, described in `skills/pa68/SKILL.md` ("House style") and
  `spec/manifest.md` 4.2:
  - UPPER stropping, with reserved words and standard modes in capitals;
  - the modes a program declares in `CamelCase`;
  - everything else in lower case, with digits and underscores.

  `make check-style` says which files differ, and `make restyle` rewrites them in place.
- **The compiler's own dialect.** At the bootstrap stage, GNU Algol 68 compiles the compiler and the runtime core.
  They keep to the subset in `doc/bootstrap.md`, "Bootstrap-safe dialect".
- **The prelude.** `rt/prelude/standard.a68` is generated: edit the texts beside it and run `make prelude`
  (`make check-prelude` verifies that it is current). A change of the prelude moves the numbers in the goldens that
  print them (`tests/ir`, `tests/opt`, `tests/modes`). Such goldens change with it, and nothing but the numbers may
  differ.
- **The documents beside the code.**
  - A new or changed diagnostic code goes into `doc/diagnostics.md` (`make check-codes`).
  - A new name that a module of the library publicizes goes into `tests/library.frozen` (`make check-library`). A name that
    is there keeps its mode and its meaning.
  - A new or changed switch goes into `doc/options.md` (`make check-options`).
  - Anything a user types or sees goes into the skill `skills/pa68` (`make check-skill`).
  - The other documents of `doc/` say what a thing does, its limits and how it is used, as it is: no history, no
    measurement and no threshold that came from one, no name of a change. Those belong to the commit message.
    A paragraph holds one thought, and headings let a reader find a fact. `doc/README.md` lists the documents, and
    `make check-docs` holds the references between them, their rules and their examples. The documents of `spec/` keep the
    same rules but for four: they are as long as their sections need, no index lists them, they name the test of a rule
    where the rule stands, and they give limits and sizes in figures. Each is cited by its sections, whose numbers never
    change.
    `spec/foundation_specification.md` is the owner's alone.
  - A new construct of the language goes into the generator of test programs, `tests/tools/a68gen.py`, as well as
    into the tests.
  - `README.md` is kept current with what a reader would do first.

## Licence

PA/68 is under the MIT licence (`LICENSE`). By sending a pull request you agree that your contribution is licensed
under it. The repository holds only work that may be published under that licence:

- **No code from GPL implementations.** No code, and no test program, may be taken from the sources of GNU Algol 68
  (GCC's front end and libga68) or of Algol 68 Genie: both are under the GNU GPL. Their documentation and the
  behaviour of their compiled tools may be consulted. The authority for what ALGOL 68 means is the Revised Report.
- **No copied test corpora.** No test programs may be copied from corpora under the GPL or of unclear licence. The
  checks read GCC's test suite from the cache that `contrib/download_prerequisites` fills. They read the MC ALGOL 68
  Test Set (available through <https://www.algol68.org>) where it is found beside that cache; where it is not,
  `make check-mcts` checks nothing. No text of either goes into the tree.
- **Others' work needs a notice.** Data or code of others that a change would add needs its licence named in
  `THIRD-PARTY-NOTICES` and in the pull request, and it is discussed in an issue first.
