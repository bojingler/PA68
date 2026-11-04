# PA/68 — Parallel ALGOL 68

PA/68 is a new implementation of ALGOL 68 as defined by the Revised Report, with
Report-faithful parallel clauses and a set of explicit, deterministic parallel extensions
(`DPAR`, `DPAR FOR`, `ASYNC`/`FUT`/`AWAIT`, `SNAPSHOT`, `PURE PROC`/`PURE OP`).
The compiler and most of the runtime are written in PA/68 itself.

The normative basis is the Foundation Specification in `spec/`.

## Status

Pre-alpha. The toolchain is being bootstrapped through GNU Algol 68 (`ga68`, part of GCC
17 and later). Nothing here is usable yet.

## Building the bootstrap stage

Requirements: GCC built with the Algol 68 front end (`ga68` on `PATH`), GNU make, Python 3
for the test tools. Third-party oracles and test corpora are fetched by
`contrib/download_prerequisites` into a cache directory outside the repository
(default `../tmp`, override with `PA68_PREREQ_DIR`).

```
contrib/download_prerequisites        # once; fetches and builds Algol 68 Genie, clones corpora
make                                   # builds stage 0 into ../build (override with O=dir)
make check                             # runs the test suites
```

Build artefacts never go into the source tree.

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
