# PA/68 — Parallel ALGOL 68

*Orthogonality is the will to power of the language designer: no exceptions, no mercy, no users.*

PA/68 is a new implementation of ALGOL 68 as defined by the Revised Report, with
Report-faithful parallel clauses and a set of explicit, deterministic parallel extensions
(`DPAR`, `DPAR FOR`, `ASYNC`/`FUT`/`AWAIT`, `SNAPSHOT`, `PURE PROC`/`PURE OP`), and a third generator `VEC` for
the libraries of graphics processors (`spec/vec.md`; `HEAP` while no library is attached, which is every run today).
A program written for the Report that uses one of these words as a mode or an operator is read with `--report`.
The compiler and most of the runtime are written in PA/68 itself.

The normative basis is the Foundation Specification in `spec/`; what of it, of the Report and of the
companions is implemented, construct by construct, is the conformance statement `spec/conformance.md`.
What comes next is in `ROADMAP.md`, what has landed in `CHANGELOG.md`; how to report a problem or propose a change
in `CONTRIBUTING.md`.

## Status

Alpha, `0.4.0` (2026-12-01; `0.1.0` on 2026-11-27: what the tools accept is sound as far as we know, and every tool
answers `--version`; `0.2.0` on 2026-11-28 closes the limits that `0.1.0` named and writes the language's scope down
in `spec/conformance.md`; `0.3.0` on 2026-11-29 compiles modules separately, with interface files, and reads the
Report's profile and POINT stropping; `0.4.0` builds for x86-64-v4 by default, has the runtime's vector kernels,
packed loops and `REAL` values in vector registers in the native code, and the `VEC` layer with simulated devices;
the next stages and what closes each are in `ROADMAP.md`),
self-hosting. The compiler is
written in PA/68 and bootstrapped through GNU Algol 68 (`ga68`, part of GCC 17 and later): stage 0 is compiled by
ga68, stage 1 by stage 0, and stage 1 reproduces itself through both compiled paths (`make stage1 check-fixpoint`
natively, `make stage1-c check-fixpoint-c` through C).

Four engines run the same typed IR (`doc/ir.md`) and agree on every test program and corpus, and with Algol 68 Genie and
GNU Algol 68 on generated programs (`make check`, `make fuzz`, generated calls of C functions against C itself by `make fuzz-ffi`,
generated parallel clauses by `make fuzz-par`, generated programs with modules against a model of the facility by
`make fuzz-mod`, lifetimes of what modules declare by `make fuzz-modlife`,
generated trims of rows against a model by `make fuzz-trims`, the whole matrix with a report by
`make nightly`; `doc/validation.md`). Where the
workspace has D. Grune's Revised MC ALGOL 68 Test Set (1979; available through <https://www.algol68.org>, not included
here), `make check` runs its 190 programs against a
table of what each must come to (`tests/mcts/expect.txt`: every output in it is judged; the marks `known:` and `!` are the
open defects):

| Engine | Tools | Notes |
|---|---|---|
| E1, the reference interpreter | `pa68run` | the authority for failures, task paths and checks |
| E2, the C backend | `pa68c`, `pa68cc`, `pa68crun` | one C translation unit per program, the shared runtime `rt/` |
| E3, the native x86-64 backend | `pa68c --native`, `pa68nc`, `pa68nrun` | the default toolchain (D50): no C compiler needed beyond assembling and linking; DWARF line tables (`doc/native.md`) |
| E4, the interactive engine | `pa68i`, `pa68i --native`, `pa68jrun` | a session of inputs on E1 or compiled and loaded into the process (`doc/repl.md`) |

The Report's transput, formats and binary transput are PA/68 text of the prelude (`rt/prelude`), and the text of a
format is checked against the Report's syntax when a program is compiled; storage is
reclaimed by a precise collector; the parallel runtime runs `DPAR`, `DPAR FOR`, `ASYNC`/`AWAIT` on a worker pool
(`PA68_WORKERS`) and the Report's parallel clauses as fibers, with the failure outcomes and task paths of the
specification (`doc/cabi.md`); every worker has a queue of its own, and a parallel loop measures its first
iterations and cuts the rest by what they cost; a long row is copied by several workers, each in a chiplet of its
own, their number measured in while the copy runs; `--opt` selects the IR optimiser (`--explain-opt` reports what it did, with positions), `pa68tune` measures the
processor's settings in, and `PA68_GC=sites` reports a run's allocation by mode and size. Output into a file or a
pipe is written in blocks, on a terminal line by line (`PA68_OUT_LINES=1`: every line as it ends; `doc/transput.md`).
A program with vector generators attaches the devices that `--vec=LIST` or `PA68_VEC` names, verified by the tool
`pa68devices`; OpenCL's and CUDA's devices (`--vec=opencl`, `--vec=cuda`) and simulated ones, a program's `VEC` storage lies in a device's
shared memory or on the heap, and the whole-row operations of `ROWS` and `PARALLEL`'s sums are offered to them where a device does them
exactly and its rates say it pays (`doc/vec.md`).
The compiler is the first customer of its own parallel extensions: its optimiser and emitters are `DPAR FOR` maps.
Integral arithmetic and `SHORTEN` wrap unless `--check=overflow`; `INT`, `REAL`, `BITS` are the 64-bit word, with three `SHORT`
sizes (8, 16, 32) and `LONG` = 128 bits for integers and bits, binary32 / binary64 / FP80 and the FP8 and FP4
formats for reals; `BYTES` is the Report's structure of 32 characters, in five lengths from 8 to 128; the elementary functions of every format are PA/68 text, correctly rounded and identical on every machine (`doc/floating.md`).
A C function is called through a formal hole, `PROC (REAL, INT32) REAL c_ldexp = NEST C "ldexp"`, on every engine: so far
with single values as parameters and results (truth values, characters, integers and words of 8 to 128 bits, the reals
from binary32 to `long double`), with structures of them by value (`MODE Division = STRUCT (INT quot, rem); PROC (INT, INT)
Division c_ldiv = NEST C "ldiv"`; a complex number is one, and `FOREIGN` is the handle onto what the C side owns), and
with names and rows as parameters, which the function borrows for the call
(`PROC (REAL, REF INT32) REAL c_frexp = NEST C "frexp"`); an object of a C library is read as a value or taken as a
name (`REF INT32 option = NEST C "&optind"`); a C function that is a pure routine by the programmer's word is
marked so and may be called where only pure routines may, in the iterations of a `DPAR FOR` for one
(`PURE PROC (REAL) REAL c_floor = NEST PURE C "floor"`); one that may wait is marked `BLOCKING`: the collector
does not wait for it, nor do the other constituents of a parallel clause (`PROC (INT32, REF [] BITS8) INT c_read =
NEST BLOCKING C "read"`); a library the program
needs is named in a pragmat,
`PR link "name" PR`, and found through `-L` (`spec/foreign_interface.md`, whose last section says what is implemented).

## Building the bootstrap stage

Requirements: GCC built with the Algol 68 front end (`ga68` on `PATH`), GNU make, Python 3
for the test tools, a Rust toolchain for the system layer (`rt/sys`). Third-party oracles and test corpora are fetched by
`contrib/download_prerequisites` into a cache directory outside the repository
(default `../tmp`, override with `PA68_PREREQ_DIR`).

A build is made for one processor level: x86-64-v4 by default, as the release packages are (AVX-512 F, BW, CD, DQ and VL
beside AVX2, BMI2 and FMA: Intel's server processors from Skylake-SP, 2017, and its client processors of Ice Lake, Tiger
Lake and Rocket Lake; AMD's from Zen 4, 2022). Every tool of the build and every program it compiles checks the
processor when it starts, and on an older one it says so and ends with status 70 (`pa68: error F-implementation: this
PA/68 was built for x86-64-v4 ...`) instead of faulting on an instruction. For an older x86-64 processor bootstrap a
build for its level, in a build directory of its own and with the variable on every `make` there: `make O=../build-v3
PA68_MARCH=x86-64-v3` (AVX2: Intel from Haswell, 2013, AMD from Excavator, 2015) or `make O=../build-x86-64
PA68_MARCH=x86-64` (any x86-64 processor), then `make O=... PA68_MARCH=... check`. Such a build compiles the tools, the
runtime, its Rust layer and the programs of the C path for its level and writes the level into `share/pa68/level`; what
it costs is the instructions it leaves out (on this machine the collector's programs, starts and the tools within 4 % of
the x86-64-v4 build's time, programs that make strings or write numbers 9 to 16 % slower at x86-64-v3 and 7 to 11 %
slower at the baseline), and the runtime's vector kernels still choose their AVX2 or AVX-512 forms by the processor at
run time. Make it on the system it is for: the C library and the C compiler's own run-time library are that system's.
Ubuntu 26.04 builds both for x86-64-v3: its `libgcc.a` holds AVX code in the helpers a program takes in for the division
of 128-bit integers (`__divti3`, `__modti3`, `__udivti3`, `__umodti3`), for conversions between them and reals
(`__floattidf`, `__fixdfti`, `__floatuntidf`), for binary128 arithmetic (`__addtf3`, `__multf3`, `__divtf3`) and for the
half-precision conversions (`__extendhfsf2`, `__truncsfhf2`), which the runtime asks for with `LONG INT` and the short
reals; so a baseline build made there still needs an x86-64-v3 processor. `make check-baseline` makes the builds for
both lower levels beside the default one and reads every object and program of each, and of an installation made from
it, for instructions beyond its level (`doc/native.md`, "The processor level of a build").

```
contrib/download_prerequisites        # once; fetches and builds Algol 68 Genie, clones corpora
make                                   # builds stage 0 into ../build (override with O=dir)
make check                             # runs the test suites (house style, every phase, the four engines, the collector, the
                                       # floating-point determinism suite, the extension libraries, the dispatch tables)
make stage1 check-fixpoint             # the compiler compiled by itself natively, compared with its own output
make stage1-c check-fixpoint-c         # the same through the C backend (needs a C compiler)
make check-workers                     # the parallel runtime at 1, 4 and 128 workers; check-gc stresses the collector
```

The checks limit themselves: every program they start has a time limit, a stack limit and a watcher on the memory it
has in use, which ends a program above 64 GiB and, when the machine runs short, the largest one running
(`PA68_CHECK_MEM_GIB`, `PA68_CHECK_RESERVE_GIB`; `doc/validation.md`, "How the checks themselves behave").

A first program, compiled natively or typed into the interactive engine (from the repository's directory):

```
echo 'BEGIN print (("Hello, world", newline)) END' > hello.a68
../build/stage0/pa68nc hello.a68 -o hello && ./hello
../build/stage1/pa68i --native
```

A tool takes the standard environment from where it stands: `../share/pa68/prelude/standard.a68` beside its own
directory, which `make` links to the tree's `rt/prelude` (and `../share/pa68/lib` to `rt/lib`); with `--gnu` the
names of GNU Algol 68 too (`ga68compat.a68` there). `--standard FILE` gives the standard environment instead, and
`--prelude FILE` a module that the program uses (`doc/options.md`).

The session takes declarations and units behind its prompt and shows the value of a unit (`6 * 7` answers `+42`);
the end of its input ends it (`doc/repl.md`). The session (`stage1/pa68i`) and the reference interpreter
(`stage1/pa68run`) that `make` builds last are the ones PA/68 builds of its own sources, and the ones an installation
ships (decision D108): they give back the storage a program no longer uses, where those of the bootstrap stage keep all
they allocate (a quarter of a kilobyte a call of an interpreted routine), and take about 1.2 times their time (five times
on a long interpreted loop; `doc/bootstrap.md`). Every tool asks for the stack it needs when it starts (8 GiB of address space
unless `PA68_STACK_KB` names a number of kilobytes), so these lines run from an ordinary shell; `make check-limits`
runs them as they stand here.

To install, `make install PREFIX=DIR`: the tools under `DIR/bin`, the runtime under `DIR/lib/pa68`, the standard
environment and the library under `DIR/share/pa68` (the skill for Claude sessions under `DIR/share/pa68/skills`), the
documents under `DIR/share/doc/pa68`. An installed tool finds its files from where it is and nothing in an
installation names the build or the tree, so an installation may be moved as a whole. Its `pa68run` and `pa68i` are
those of stage 1, the other tools those of the bootstrap stage (which contain the run-time library of the compiler that
built them); the tools need a C compiler (`cc`). With
`DIR/bin` on the `PATH` the first program is `pa68nc hello.a68 -o hello && ./hello`; `make check-install` installs into
a scratch directory, moves the installation and runs the first program by every tool from there.

Every switch of the compiler and its tools is in `doc/options.md`: which tool takes which, the checks of
`--check`, the optimiser and the tuning items, the wrappers, the statuses, the pragmats, and what the
environment sets. Every tool answers `--help` and refuses a switch it does not know. Every code a tool says
(`E-` for a refusal, `W-` for a warning, `F-` for a failure at run time), with its meaning, the pass that says it
and a test that shows it, is in `doc/diagnostics.md`.

For Claude sessions that write, review or run programs with PA/68 there is a skill to import, `skills/pa68`
(`skills/README.md` says how): the tools, the house style, the Report's idioms and traps, what costs time and
storage, the extensions, with examples that `make check-skill` runs on the engines.

A program reaches a library, or a module of its own in a file beside it, by naming it in an `ACCESS` clause: the module
`ROWS` is the file `rows.a68` in the working directory, the program's directory, a directory of `-I`, of `PA68_LIB`, or
the library beside the prelude (`rt/lib`; `doc/libraries.md`). The module facility is the one of Lindsey and Boom (ALGOL
Bulletin 43); `spec/modules.md` restates it, marks what PA/68 adds, and lists in its section 10 what the implementation
does not do yet. An access clause invokes its modules and revokes them behind its clause, postludes included, wherever
it stands: around the program, or in a routine, a loop or a module's text, where every invocation has storage of its own
(`doc/libraries.md`). A module may also be declared in any range of a program, like any other declaration, and uses what
the ranges around it declare; a module may publicize modules of its own. A module in a file of its own may be compiled
separately (`pa68nc -c rows.a68 -o rows.o` writes `rows.o` and its interface `rows.pa68i`); a program compiled where the
interface is found uses it in place of the source, and the wrapper links the objects: `pa68nc prog.a68 -o prog`. It runs
as fast as the program compiled whole (the interface carries the routines the optimiser may put in place), and a module
compiled separately is invoked by the program's access clause once (`spec/modules.md` section 10 has what is not built
yet). The library there is PA/68 text: elementwise operations on rows (`ROWS`), map, reduce, scan and sort (`PARALLEL`),
a seeded generator (`RANDOM`), and the beginning of the standard library: searching, counting, comparing, cutting and
making texts (`TEXTS`: `ACCESS TEXTS BEGIN print (find_text (line, "needle")) END`; `split`, `lines`, `words`, `join`,
`replace_text`, `translate`) and the classes and the case of the characters of all of Unicode (`CHARS`: `is_alpha`,
`to_upper`, `upper`, `lower`), whose routines search a short text where it stands and a long one with every worker;
UTF-8 both ways (`ENCODINGS`: `utf8_of`, `text_of_utf8`, `is_utf8`) and texts as a C function takes and gives them
(`CTEXTS`: `text_at (c_getenv (c_string ("HOME")[1]))`). The whole-row work of `ROWS`, the sums of `PARALLEL` and the
searches and counts of one character in `TEXTS` are done by vector kernels of the runtime, in AVX2 or AVX-512 as the
processor has them, with the library's own results bit for bit (a sum of a million reals in a ninth of the time, a
search of a million characters in a sixtieth; `doc/libraries.md`, "The runtime's vector kernels").

Build artefacts never go into the source tree. Sources follow one house style (`doc/bootstrap.md`,
decision D30 in the manifest's companions): `make check-style` verifies it, `make restyle` restores it.
The standard prelude `rt/prelude/standard.a68` is generated from the texts beside it by `make prelude`;
`make check-prelude` verifies that it is current.

## Layout

| Directory | Contents |
|---|---|
| `spec/` | Foundation Specification and its companion documents |
| `doc/` | implementation documentation (architecture, bootstrap) |
| `src/` | the compiler, in PA/68: `lex`, `syntax`, `sema`, `ir`, `engine` (E1), `backend` (E2, E3), `driver`, `sysio`, `boot` |
| `rt/` | the runtime: the prelude and libraries in PA/68 (`prelude`, `core`, `lib`), the C ABI and the parallel runtime (`c`), the system layer in Rust (`sys`) |
| `tests/` | own test programs and the test tools |
| `tools/` | the wrapper scripts (`pa68cc`, `pa68nc`, `pa68jrun`, ...) and the house-style spellings |
| `contrib/` | helper scripts |

Editor support lives in a repository of its own, [`language-algol-68`](https://github.com/bojingler/language-algol-68): ALGOL 68 in
Atom and Pulsar (grammar, snippets, editor settings), with a TextMate grammar that GitHub's Linguist can take for highlighting on
github.com. Its tests compare the grammar with this compiler's lexer (`test/lexer-diff.js --lexer ../build/stage0/pa68lex`).

## Licence

MIT, see `LICENSE`. One file holds data that is not ours: the tables of `rt/lib/chartables.a68` are generated
from the Unicode Character Database and are used under the Unicode License V3, whose notice is
`rt/lib/UNICODE-LICENSE.txt`. The tools of the bootstrap stage contain GCC's run-time libraries (libga68 and parts
of libgcc), linked statically under the GCC Runtime Library Exception, and the runtime's system layer, which every
program PA/68 compiles links, contains Rust's standard library, used under the MIT License: `THIRD-PARTY-NOTICES`
names them, with the notices that go with copies.

 *"A great improvement on its successors."*
 *- Tony Hoare on ALGOL 60*
