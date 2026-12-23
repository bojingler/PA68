# The page: building, testing, publishing

For those who build [the page that runs programs in a browser](../web.md), or publish it. How its interpreter is made is
in [Inside](inside.md).

## Building it

```sh fragment
contrib/download_prerequisites --only wasm   # wasi-sdk 35.0 and Rust 1.100.1 with wasm32-wasip1, into ../tmp/wasm
make web                                     # into ../build/web (O=...)
make check-web                               # the run, transput, library, module tests and corpora on it, under Node
make check-webpage                           # the page, as its package holds it
```

### What `make web` writes

Into `$(O)/web`, beside the page:

| File | What it is |
|---|---|
| `pa68run.wasm` | the interpreter |
| `pa68run.map` | what the linker took into it |
| `pa68.js` | the glue (`web/pa68.js`), for a page's worker and for Node |
| `node-run.js`, `pa68wrun` | the interpreter under Node with the command line of `pa68run` (`web/node-run.js`, `tools/pa68wrun.in`): the engine of `check-web` |

### The toolchain

It lies under the prerequisites' cache (`WASM_DIR`, `WASI_SDK`, `WASM_CARGO` and `NODE` in the Makefile). Node is not
fetched with it: name yours in `NODE`.

`make all` and every check but `check-web` and `check-webpage` need none of it. Where it is not there:

- `make check-web` and `make check-webpage` say "not tried: no WebAssembly toolchain" and end with 0;
- `make web` stops with 2.

## Its files

| File | What it is |
|---|---|
| `index.html`, `page.css`, `page.js` | the page: its text, its look, and what its buttons do |
| `runner.js` | the runs: it loads the interpreter, the standard environment and the library once, starts the worker, and ends it for Stop |
| `worker.js` | the worker: it runs every program in a fresh instance |
| `selftest.html`, `selftest.js` | the self-test page |
| `examples.js`, `files.js`, `expected.js` | written by `web/gen_page.py`: the menu, the files to load, what every example must come to |

`web/gen_page.py` also writes the release into the two pages.

## The examples

Every example is a program of its own in `web/examples`:

| File | What it holds |
|---|---|
| `NAME.a68` | the program |
| `NAME.in` | its input, if it reads any |
| `NAME.out` | its output |
| `NAME.diag`, `NAME.status` | the diagnostics and the exit status of the one that fails |
| `menu.txt` | every name once, in the menu's order, with its title |

No example makes a `LONG REAL`, a `LONG LONG REAL` or a `LONG COMPL`, directly or through a routine that yields one: the
interpreter [refuses them](../web.md#long-real).

`make check-examples` runs the examples on the engines of the command line, with the optimiser and without it. It needs
no WebAssembly toolchain.

## The self-test page

`selftest.html` runs every example in the visitor's browser, and a program for each thing the page says of itself. It
compares what they write, and how they end, with what they must come to.

It also asks for the least numbers of `REAL`. A library that shares the browser's process can set the processor to take
them for 0. The page then says that this browser does not compute as PA/68 does.

## Its check

`make check-webpage` unpacks the package and tries it as it would be served.

### What it asks

- the package holds nothing but the page, and the menu exactly the programs of `web/examples`;
- no file names another host but in a link, and every address loaded from names the release;
- the cases of the self-test page hold, Stop in an endless loop and memory that runs out among them;
- a page that lacks a file says so, and another try loads what lacked;
- a Stop works without the server;
- the workflow's step of shell commands takes the package of a release, and stops where the release has none or its sum
  is wrong.

### Under Node, and in a browser

The runs go through the page's own `runner.js` and `worker.js` under Node, where worker threads stand in for a browser's
workers. A browser is used where one is named:

| Variable | What it does |
|---|---|
| `WEB_BROWSER=PROGRAM` | a Chromium, in which the page and the self-test page are worked by keys and clicks, without a window |
| `WEB_BROWSER_SWITCHES` | the switches the browser needs on a machine |
| `WEB_SHOTS=DIR` | keeps pictures of the page |

Without a browser the check says that this part was not tried.

## The package

`make web-package` writes `$(O)/web-package/pa68-VERSION-web.tar.gz` and its `.sha256`: one directory that any web
server can serve. Packing the same build again gives the same bytes.

It holds the page, the interpreter, the standard environment, the library, the licence and the notices.

`web/pack_page.py` holds `THIRD-PARTY-NOTICES` to the module before it packs. The section on the web package must name:

- every library the linker took something from, by its map;
- every Rust crate among them;
- the versions of Rust and of wasi-libc.

It also refuses a file that names the home directory or the repository's.

### What it carries

`pa68run.wasm` holds, beside PA/68's own text:

- wasi-libc and its `libsetjmp`, with parts from musl, cloudlibc and dlmalloc;
- Rust's standard library for `wasm32-wasip1`, with the crates it is built from. Among them is `compiler_builtins`, the
  arithmetic of `long double` and of 128-bit integers in software.

The package carries the page, the preludes and the library besides, with the Unicode data of `rt/lib/chartables.a68`.

`THIRD-PARTY-NOTICES`, section 4, names them and their notices.

## Its publication

The workflow `.github/workflows/pages.yml` publishes the page of a release on GitHub Pages. It is started by hand and
needs:

- the web package and its `.sha256`, attached to that release;
- Pages enabled for the repository, with GitHub Actions as the source.

It checks the package against its sum before it publishes it.
