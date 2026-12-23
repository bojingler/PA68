# The processor

Which instructions the build, the runtime and the emitted text may use, and what the optimiser does for native code.

## The processor level of a build

A build is made for one level. `PA68_MARCH` of the Makefile names it:

| Value | For |
|---|---|
| `x86-64-v4` | processors with AVX-512; the default, and the level of the packages |
| `x86-64-v3` | processors with AVX2 |
| `x86-64` | every x86-64 processor |

### What it reaches

- The tools of the bootstrap stage, and the C objects of the runtime.
- The system layer in Rust. Rust's own library stays as it is shipped.
- The programs of the C path.
- The default level of the native emitter, through the file `level` beside the preludes.

A build directory that is made again with another level makes its objects again. Any other value of `PA68_MARCH` stops
`make`.

Where the file `level` is missing, the emitter takes x86-64-v4.

### The start check

Every program begins with a check (`rt/c/pa68start.c`), compiled for the oldest level. On an older processor it writes a
line and ends the program with class `implementation`, exit status 70.

It runs before `main`, by the priority of its constructor. It stands last on the link line, so that it does not move the
runtime's code.

`PA68_ISA` set to a lower level lets it fire on any machine.

### How the level of a processor is found

`rt/c/pa68isa.h` decides it, for the start check and for the runtime. A level counts only where the processor announces
every feature of it, and the system keeps the state of its registers.

### How the level of a build is checked

`tests/tools/baseline-check.py` reads the instructions of every object, archive and program. A run on one machine says
nothing about an older one.

A function beyond the level fails, unless a rule in `BASELINE_RULES` of the Makefile names it with its reason. Functions
from the system's own static libraries are counted apart.

Some instructions belong to no level, and need a rule at every level: those for ciphers, hashes and random numbers,
AMD's own extensions, and those of AVX-512 beyond the parts F, BW, CD, DQ and VL.

### Lower levels

`make check-baseline` makes a build for each lower level, and scans it. A build made here still holds the system's
static helpers, which are made for the system's level.

## The level of the C

The C of the build is compiled at `-O2`. Some flags fix what the text means, whatever the level: `-fwrapv`,
`-fno-strict-aliasing`, `-ffp-contract=off`, and no built-in elementary functions.

`tests/tools/optlevel-check.py` reads the level of every unit from its debugging information.

## Blanks of a new row

A new row of characters holds blanks. Natively, where the elements hold no rows, the first element is made and then
copied over the rest (`pa_n_init_at` in `rt/c/pa68native.c`). Elements with rows inside are made one by one.

`tests/tools/blankcost-check.py` bounds the price against a row that is only cleared.

## The upper halves of the vector registers

### The trap

The emitted text for reals is legacy SSE. Such an instruction keeps the upper half of its register. If code before it
left upper halves in use, it waits for the register's old value.

The results are the same. Only the time shows it, and only until the system takes the processor away once.

### What is done

Every C object that is linked with native text is compiled so that a function clears the upper halves before it returns
(`PA68_RT_CFLAGS`). `tests/tools/upper-check.py` reads the objects for it.

### What is left

A C function of the program's own may leave the upper halves in use. The native text behind the call then waits.

## The optimiser and native code

`--opt` rewrites the IR before every engine: [the optimiser](../ir/optimiser.md). The emitter adds what only it can
know:

- arithmetic, comparisons and subscript checks are in place;
- a comparison and the branch behind it are one;
- a value that is loaded, stored or selected once is read or written where it lies;
- fields of a structure behind a name are read through a base register;
- a result that the next instruction uses stays in `%rax`.

`tests/run/bases.a68` has instructions that need two base registers.

[The emitter](emitter.md) has the rules for each.

### Rounds of emission

The text of a routine is the value of a pure routine, `emit_chunk`. A `DPAR FOR` runs it for every routine. The modes
that it needs are computed before.

## ENTIER and ROUND in place

`ENTIER` and `ROUND` of a `REAL` or a shorter real are a few instructions in place, with one test for a value beyond the
integers. Those of a `LONG REAL` call the runtime.

Through C they have the same form (`pa_entier` and `pa_round` in `rt/c/pa68rt.h`).

### Beyond the integers

The rest is in a part of the text for cold code. It yields the low bits of the number, and 0 for an infinity or a NaN.
With the overflow check on, it is the failure `F-integral-overflow`.

`tests/tools/cold-check.py` holds where that code stands.

## ELEM of bits in place

It is a bit test. A constant place within the width is compared with nothing. Any other place takes one unsigned
comparison, which finds both ends.

With the bounds check that comparison leads into the cold part, where the failure stands. Without the check it leads over
the bit test, and the result is `FALSE`. `tests/tools/cold-check.py` reads both forms.

## Cold code

`cold_line` writes into the part of a routine that lies in `.text.unlikely`, with a frame description of its own. Any
path that a loop never takes may go there.

For `ENTIER` and `ROUND` nothing is called there that returns. So a loop's variables keep their registers
(`tests/simd/homes_whole.a68`).

The checks of complex and of long results are there too. They call the runtime, which may return, so
[homes are kept around the call](loops.md#around-a-call).

## Facts about a processor

A target has a record `Cpu` (`src/backend/targets.a68`): cache lines, prefetching, alignment of loops, the width of
vectors, and the bounds of the inliner.

- `--cpu=NAME` chooses a record, and `--tune=ITEM,…` changes single facts.
- `make tune` measures them on the machine, over the programs of `tests/tune`, and writes `cpu.tune`, which the
  compiling wrappers read. `TUNE_BIG=1` adds the compiler itself.
- `make ab` compares one program under several settings (`tests/tools/ab-check.py`).

`doc/options.md` lists the names.
