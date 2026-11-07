# PA/68 — Parallel ALGOL 68

PA/68 is a new implementation of ALGOL 68 as defined by the Revised Report, with
Report-faithful parallel clauses and a set of explicit, deterministic parallel extensions
(`DPAR`, `DPAR FOR`, `ASYNC`/`FUT`/`AWAIT`, `SNAPSHOT`, `PURE PROC`/`PURE OP`).
The compiler and most of the runtime are written in PA/68 itself.

The normative basis is the Foundation Specification in `spec/`.

## Status

Pre-alpha. The compiler is written in PA/68 and bootstrapped through GNU Algol 68 (`ga68`,
part of GCC 17 and later): stage 0 is compiled by ga68, stage 1 by stage 0 through the C
backend, and stage 1 reproduces itself (`make stage1 check-fixpoint`). Two engines run the
same typed IR, the reference interpreter (`pa68run`) and the C backend (`pa68c`, `pa68cc`);
the Report's transput, formats and binary transput are PA/68 text of the prelude. A third engine,
the native x86-64 backend (`pa68c --native`, `pa68nc`, `pa68nrun`, `doc/native.md`; `--opt` selects the IR optimiser, `doc/ir.md`; `pa68tune` measures the processor's settings in), runs the same
programs without a C compiler and reclaims storage with a precise collector (`doc/cabi.md`); the parallel
runtime is not there yet (`doc/`, `spec/`).

## Building the bootstrap stage

Requirements: GCC built with the Algol 68 front end (`ga68` on `PATH`), GNU make, Python 3
for the test tools, a Rust toolchain for the system layer (`rt/sys`). Third-party oracles and test corpora are fetched by
`contrib/download_prerequisites` into a cache directory outside the repository
(default `../tmp`, override with `PA68_PREREQ_DIR`).

```
contrib/download_prerequisites        # once; fetches and builds Algol 68 Genie, clones corpora
make                                   # builds stage 0 into ../build (override with O=dir)
make check                             # runs the test suites (house style, every phase, the three engines, the collector, the
                                       # floating-point determinism suite, the extension libraries)
make stage1 check-fixpoint             # the compiler compiled by itself, compared with its own output
```

Build artefacts never go into the source tree. Sources follow one house style (`doc/bootstrap.md`,
decision D30 in the manifest's companions): `make check-style` verifies it, `make restyle` restores it.

## Layout

| Directory | Contents |
|---|---|
| `spec/` | Foundation Specification and its companion documents |
| `doc/` | implementation documentation (architecture, bootstrap) |
| `src/` | the compiler, in PA/68 |
| `rt/` | the runtime, in PA/68 |
| `sys/` | hardware-level runtime layer, in Rust |
| `boot/` | bootstrap tooling |
| `tests/` | own test programs and tools |
| `contrib/` | helper scripts |

## Licence

MIT, see `LICENSE`.
