# PA/68 — Parallel ALGOL 68

*Orthogonality is the will to power of the language designer: no exceptions, no mercy, no users.*

PA/68 is a new implementation of ALGOL 68 as defined by the Revised Report, with Report-faithful parallel clauses and a
set of explicit, deterministic parallel extensions (`DPAR`, `DPAR FOR`, `ASYNC`/`FUT`/`AWAIT`, `SNAPSHOT`, `PURE
PROC`/`PURE OP`), and a third generator `VEC` for the libraries of graphics processors. A program written for the
Report that uses one of these words as a mode or an operator is read with `--report`. The compiler and most of the
runtime are written in PA/68 itself.

The normative basis is the Foundation Specification in `spec/`; what of it, of the Report and of the companions is
implemented, construct by construct, is the conformance statement `spec/conformance.md`. What comes next is in
`ROADMAP.md`, what has landed in `CHANGELOG.md`; how to report a problem or propose a change in `CONTRIBUTING.md`.

## Status

Alpha, `0.4.0` (2026-12-01), self-hosting: the compiler is bootstrapped through GNU Algol 68 (`ga68`, part of GCC 17
and later); stage 0 is compiled by ga68, stage 1 by stage 0, and stage 1 reproduces itself natively and through C.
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
  specification's failure outcomes (`doc/cabi.md`). The compiler's optimiser and emitters are `DPAR FOR` maps.
- Native code that uses the processor's vector units, and an IR optimiser (`--opt`; `doc/native.md`).
- Modules as Lindsey and Boom define them, reached through `ACCESS` and compiled separately with interface files
  (`spec/modules.md`), and a library of them: rows, map, reduce, scan and sort, texts, Unicode characters, UTF-8
  (`doc/libraries.md`).
- C functions called through formal holes on every engine, `PROC (REAL, INT32) REAL c_ldexp = NEST C "ldexp"`
  (`spec/foreign_interface.md`).
- `VEC` storage that may lie in memory shared with an OpenCL or CUDA device, or a simulated one (`--vec=LIST`, checked
  by `pa68devices`), where whole-row operations are computed when the device does them exactly and it pays
  (`spec/vec.md`, `doc/vec.md`).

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
```

A build is made for one processor level: x86-64-v4 (AVX-512: Intel from Skylake-SP and Ice Lake, AMD from Zen 4) by
default, as the release packages are. On an older processor every tool and every program it compiles says so and ends
with status 70. For an x86-64-v3 (AVX2) or a plain x86-64 processor, bootstrap a build of that level in a directory of
its own, with the variable on every `make` there: `make O=../build-v3 PA68_MARCH=x86-64-v3`. `doc/native.md`, "The
processor level of a build", says what such a build costs and why it is made on the system it is for.

A first program, compiled natively or typed into the interactive engine (from the repository's directory):

```
echo 'BEGIN print (("Hello, world", newline)) END' > hello.a68
../build/stage0/pa68nc hello.a68 -o hello && ./hello
../build/stage1/pa68i --native
```

The session takes declarations and units behind its prompt and shows the value of a unit (`6 * 7` answers `+42`); the
end of its input ends it (`doc/repl.md`). `make check-limits` runs these lines as they stand here.

## Installing and using

`make install PREFIX=DIR` puts the tools under `DIR/bin`, the runtime under `DIR/lib/pa68`, the standard environment,
the library and the skill for Claude sessions under `DIR/share/pa68`, and the documents under `DIR/share/doc/pa68`. An
installation may be moved as a whole; its tools need a C compiler (`cc`) to link. With `DIR/bin` on the `PATH` the
first program is `pa68nc hello.a68 -o hello && ./hello`.

Every switch, pragmat, status and environment variable of the tools is in `doc/options.md`; every code a tool says
(`E-` for a refusal, `W-` for a warning, `F-` for a failure at run time) is in `doc/diagnostics.md`. Every tool answers
`--help`. A program reaches a library module, or a module of its own in a file beside it, by naming it in an `ACCESS`
clause (`ACCESS TEXTS BEGIN print (find_text (line, "needle")) END`; `doc/libraries.md`). For Claude sessions that
write, review or run programs with PA/68 there is a skill to import, `skills/pa68` (`skills/README.md` says how).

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
