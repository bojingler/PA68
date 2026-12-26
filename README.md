# PA/68 — Parallel ALGOL 68

*Orthogonality is the will to power of the language designer: no exceptions, no mercy, no users.*

PA/68 is a new implementation of ALGOL 68 as defined by the Revised Report, with Report-faithful parallel clauses and a
set of explicit, deterministic parallel extensions (`DPAR`, `DPAR FOR`, `ASYNC`/`FUT`/`AWAIT`, `SNAPSHOT`, `PURE
PROC`/`PURE OP`), and a third generator `VEC` for the libraries of graphics processors. A program written for the
Report that uses one of these words as a mode or an operator is read with `--report`. The compiler and most of the
runtime are written in PA/68 itself.

The normative basis is the Foundation Specification in `spec/`, and `spec/conformance.md` says what of it is
implemented; "Documentation" below lists every document.

## Status

Alpha, `0.5.0` (2026-12-06; the work since is `0.6.0-dev`), self-hosting: the compiler is bootstrapped through GNU
Algol 68 (`ga68`, part of GCC 17 and later); stage 0 is compiled by ga68, stage 1 by stage 0, and stage 1 reproduces
itself natively and through C.
What each release brought is in `CHANGELOG.md`; the stages to `1.0.0` and what closes each are in `ROADMAP.md`.

Four engines run one typed IR (`doc/ir.md`) and agree on every test program and corpus, and with Algol 68 Genie and
GNU Algol 68 on generated programs. Where the workspace has D. Grune's Revised MC ALGOL 68 Test Set (available through
<https://www.algol68.org>, not included here), its 190 programs are checked against a table of what each must come to.
`doc/validation.md` describes every check and generator.

| Engine | Tools | Notes |
|---|---|---|
| E1, the reference interpreter | `pa68run` | the authority for failures, task paths and checks |
| E2, the C backend | `pa68c`, `pa68cc`, `pa68crun` | one C translation unit per program, the shared runtime `rt/` |
| E3, the native x86-64 backend | `pa68c --native`, `pa68nc`, `pa68nrun` | the default toolchain: no C compiler needed beyond assembling and linking (`doc/native.md`) |
| E4, the interactive engine | `pa68i`, `pa68i --native`, `pa68jrun` | a session of inputs on E1 or compiled and loaded into the process (`doc/repl.md`) |

What the implementation has, and where it is described:

- The Report's transput, formats and binary transput, as PA/68 text of the prelude (`doc/transput.md`).
- `INT`, `REAL` and `BITS` are the 64-bit word, with three `SHORT` sizes and `LONG` = 128 bits for integers and bits;
  the reals are FP4, FP8, binary32, binary64 and FP80, their elementary functions correctly rounded and identical on
  every machine (`doc/floating.md`). Integral arithmetic wraps unless `--check=overflow`.
- A precise collector; the extensions run on a pool of workers, the Report's parallel clauses as fibers, with the
  specification's failure outcomes (`doc/cabi/tasks.md`). The compiler's optimiser and emitters are `DPAR FOR` maps.
- Native code that uses the processor's vector units, and an IR optimiser (`--opt`; `doc/native.md`). With `-g` a native
  program shows its variables and modes in `gdb`, and a package for `gdb` its logical tasks (`doc/native/debugging.md`).
- Modules as Lindsey and Boom define them, reached through `ACCESS` and compiled separately with interface files
  (`spec/modules.md`), and a library of them: rows, map, reduce, scan and sort, texts, Unicode characters, UTF-8
  (`doc/libraries.md`).
- C functions called through formal holes on every engine, `PROC (REAL, INT32) REAL c_ldexp = NEST C "ldexp"`
  (`spec/foreign_interface.md`).
- `VEC` storage that may lie in memory shared with an OpenCL or CUDA device, or a simulated one (`--vec=LIST`, checked
  by `pa68devices`), where whole-row operations and the bodies of pure `DPAR FOR` loops are computed when the device does
  them exactly and it pays (`spec/vec.md`, `doc/vec.md`).

## Building

Requirements: GCC built with the Algol 68 front end (`ga68` on `PATH`), GNU make, Python 3 for the test tools, a Rust
toolchain for the system layer (`rt/sys`). Third-party oracles and test corpora are fetched by
`contrib/download_prerequisites` into a cache directory outside the repository (default `../tmp`, override with
`PA68_PREREQ_DIR`).

```
contrib/download_prerequisites        # once; fetches and builds Algol 68 Genie, clones corpora
make                                   # builds stage 0 into ../build (override with O=dir)
make check                             # the test suites (doc/validation.md lists what they run)
make stage1 check-fixpoint             # the compiler compiled by itself natively, compared with its own output
make stage1-c check-fixpoint-c         # the same through the C backend (needs a C compiler)
make web check-web check-webpage       # the reference interpreter for a browser, and its page (contrib/download_prerequisites --only wasm)
```

A build is made for one processor level: x86-64-v4 (AVX-512: Intel from Skylake-SP and Ice Lake, AMD from Zen 4) by
default, as the release packages are. On an older processor every tool and every program it compiles says so and ends
with status 70. For an x86-64-v3 (AVX2) or a plain x86-64 processor, bootstrap a build of that level in a directory of
its own, with the variable on every `make` there: `make O=../build-v3 PA68_MARCH=x86-64-v3`. `doc/native/processor.md`,
"The processor level of a build", says what such a build costs and why it is made on the system it is for.

A first program, compiled natively or typed into the interactive engine (from the repository's directory):

```
echo 'BEGIN print (("Hello, world", newline)) END' > hello.a68
../build/stage0/pa68nc hello.a68 -o hello && ./hello
../build/stage1/pa68i --native
```

The session takes declarations and units behind its prompt and shows the value of a unit (`6 * 7` answers `+42`); the
end of its input ends it (`doc/repl.md`). `make check-limits` runs these lines as they stand here.

## In the browser

`web/` holds a page that runs ALGOL 68 programs in a browser: a menu of examples, a box for a program and one for its
input. **It is not online yet**: it is to be published on GitHub Pages with release 0.6.0. Until then you build it and
open it on your own machine:

```
contrib/download_prerequisites --only wasm     # the WebAssembly toolchain, once
make web                                       # the page, in ../build/web
python3 -m http.server --bind 127.0.0.1 --directory ../build/web 8000     # then open http://127.0.0.1:8000
```

A program runs in the browser itself, on the reference interpreter built for WebAssembly, and nothing is sent anywhere.
It has less there than on the command line: no C functions, no `LONG REAL`, less memory, and files in memory only
(`doc/web.md`).

`make web-package` packs the page for a release. The workflow `.github/workflows/pages.yml`, started by hand, publishes
the package of a release that has one.

## Installing and using

`make install PREFIX=DIR` puts the tools under `DIR/bin`, the runtime under `DIR/lib/pa68`, the standard environment,
the library, the package for `gdb` and the skill for Claude sessions under `DIR/share/pa68`, and the documents under `DIR/share/doc/pa68`. An
installation may be moved as a whole; its tools need a C compiler (`cc`) to link. With `DIR/bin` on the `PATH` the
first program is `pa68nc hello.a68 -o hello && ./hello`.

Every switch, pragmat, status and environment variable of the tools is in `doc/options.md`; every code a tool says
(`E-` for a refusal, `W-` for a warning, `F-` for a failure at run time) is in `doc/diagnostics.md`. Every tool answers
`--help`. A program reaches a library module, or a module of its own in a file beside it, by naming it in an `ACCESS`
clause (`ACCESS TEXTS BEGIN print (find_text (line, "needle")) END`; `doc/modules.md`, `doc/libraries.md`). For Claude sessions that
write, review or run programs with PA/68 there is a skill to import, `skills/pa68` (`skills/README.md` says how).

## Documentation

The documents are files of the repository, in Markdown but for the licence and the notices. An installation has the
README, the licence, the notices, the change log, the roadmap, `doc/` and `spec/` under `share/doc/pa68`, and the
skill under `share/pa68/skills`. `doc/README.md` lists the documents of `doc/` by the question they answer.

The language, as PA/68 defines it:

| Document | What it says |
|---|---|
| `spec/foundation_specification.md` | the Foundation Specification: the Revised Report implemented faithfully, parallelism that keeps its meaning, and the extensions with their deterministic meaning |
| `spec/manifest.md` | every choice the Report leaves to an implementation, as PA/68 makes it: sizes, precisions, characters |
| `spec/modules.md` | modules and separate compilation, after Lindsey and Boom, with what is not built yet |
| `spec/foreign_interface.md` | how programs call code outside the language (C functions and objects, through formal holes) and how the runtime reaches the operating system |
| `spec/vec.md` | the generator `VEC` and the devices its storage may lie with |
| `spec/observability.md` | diagnostics, tracing and debugging |
| `spec/assessments.md` | three places where the Report leaves behaviour undefined or its model no longer fits: the options and PA/68's choice |
| `spec/conformance.md` | what of all this is implemented, construct by construct |

Using the tools:

| Document | What it says |
|---|---|
| `doc/glossary.md` | the terms of the project's documents, diagnostics, commit messages and roadmap, each with where it is defined |
| `doc/options.md`, `doc/options/` | every switch, pragmat, status and environment variable of every tool |
| `doc/differences.md` | what PA/68 leaves out, with what to write instead, and what it accepts beyond the Report |
| `doc/diagnostics.md`, `doc/diagnostics/` | every code a tool says (`E-`, `W-`, `F-`), with a test that shows it; the cases of a code, with examples |
| `doc/repl.md` | the interactive engine `pa68i` and its sessions |
| `doc/transput.md`, `doc/transput/` | files, event routines, formats, numbers as text, streams, and what PA/68 adds to the Report's transput |
| `doc/modules.md` | how modules are found, elaborated and compiled by themselves |
| `doc/libraries.md`, `doc/libraries/` | the library modules: rows, parallel maps, reductions, scans and sorts, random numbers, texts, characters, encodings, and how to write routines of the same kind |
| `doc/foreign.md` | how a program's C libraries and symbols are found, what is refused, and what to do then |
| `doc/floating.md`, `doc/floating/inside.md` | what a program can expect of reals, and how the engines keep it |
| `doc/vec.md`, `doc/vec/` | `VEC` storage on OpenCL's, CUDA's and simulated devices, and `pa68devices`; for contributors the offer, the scheduler and the backends |
| `doc/purity.md` | which routines of the standard environment a deterministic body or a pure routine text may call (generated) |
| `skills/pa68` | a skill for Claude sessions that write, review or run programs with PA/68 (`skills/README.md` says how to import it) |

Inside the implementation:

| Document | What it says |
|---|---|
| `doc/ir.md`, `doc/ir/` | the typed intermediate representation that the four engines run, and the optimiser |
| `doc/cabi.md`, `doc/cabi/` | how values are represented, storage, calls of C and callbacks, failures, tasks and the pool |
| `doc/native.md`, `doc/native/` | the native backend and its runtime: the emitter, frames and stacks, the collector, the processor |
| `doc/bootstrap.md` | how PA/68 is bootstrapped through GNU Algol 68 and then compiles itself |
| `doc/web.md`, `doc/web/` | the reference interpreter built for WebAssembly and the page that runs it in a browser: what a program has there and what it has not, the examples, the package and its publication |
| `doc/validation.md`, `doc/validation/` | every check, generator and oracle, and what a change must pass |

The project: `ROADMAP.md` (what comes next, the releases up to `1.0.0` and what closes each), `CHANGELOG.md` (what
has landed, day by day), `CONTRIBUTING.md` (how to report a problem or propose a change, and the house style),
`LICENSE` and `THIRD-PARTY-NOTICES` (the licence, and the notices of others' work that builds contain).

## Layout

| Directory | Contents |
|---|---|
| `spec/` | Foundation Specification and its companion documents |
| `doc/` | implementation documentation (architecture, bootstrap, options, diagnostics, checks) |
| `src/` | the compiler, in PA/68: `lex`, `syntax`, `sema`, `ir`, `engine` (E1), `backend` (E2, E3), `driver`, `sysio`, `boot` |
| `rt/` | the runtime: the prelude and libraries in PA/68 (`prelude`, `core`, `lib`), the C ABI and the parallel runtime (`c`), the system layer in Rust (`sys`) |
| `tests/` | own test programs and the test tools |
| `tools/` | the wrapper scripts (`pa68cc`, `pa68nc`, `pa68jrun`, ...) and the house-style spellings |
| `contrib/` | helper scripts |

Build artefacts never go into the source tree; the house style and the generated prelude are in `CONTRIBUTING.md`.

Editor support lives in a repository of its own, [`language-algol-68`](https://github.com/bojingler/language-algol-68): ALGOL 68 in
Atom and Pulsar (grammar, snippets, editor settings), with a TextMate grammar that GitHub's Linguist can take for highlighting on
github.com.

## Licence

MIT, see `LICENSE`. One file holds data that is not ours: the tables of `rt/lib/chartables.a68` are generated from the
Unicode Character Database and are used under the Unicode License V3, whose notice is `rt/lib/UNICODE-LICENSE.txt`.
The tools of the bootstrap stage contain GCC's run-time libraries, and every program PA/68 compiles contains Rust's
standard library: `THIRD-PARTY-NOTICES` names them, with the notices that go with copies.

 *"A great improvement on its successors."*
 *- Tony Hoare on ALGOL 60*
