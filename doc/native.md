# The native backend (engine E3)

The native backend turns the typed IR (`doc/ir.md`) into x86-64 System V assembly, bit compatible
with the C backend's representation (`doc/cabi.md`): values, frames, environ ages and the runtime are
shared, so E3 code links with the runtime core and E2 versus E3 differential runs compare programs.
This document records what is implemented; the plan is `plan/e3_design.md`. Milestone C of the
Foundation (§11.3), the stage ladder on E3 with the precise collector scanning its frames, was reached on 2026-11-07.

## Slice S1: the runtime for a backend without a C compiler

**Entry points.** The C backend inlines the ABI text's helpers (`rt/c/pa68rt.h`, `static inline`).
`rt/c/gen_entry.py` generates `rt/c/pa68entry.c`, which exports every helper as a linkable function
`pa_x_<name>` with the same signature (`pa_x_add`, `pa_x_ds_alloc`, `pa_x_fail`, the `pa_x_h_*` holes,
semaphores, futures; 102 at the time of writing), compiled into `libpa68rt.a`. E3 code calls them by
symbol; E2 is untouched.

**Positions.** `pa_pos` (the unit's node table) is `static` in every unit. The runtime library prints
the program's positions through `pa_pos_hook`, a shared state cell the program's `main` sets
(`pa_pos_hook = pa_pos`); a library TU's own `pa_pos` forwards to it.

**Mode descriptors** (`rt/c/pa68desc.h`, decision D25 candidate). One `pa_desc` per canonical mode:
kind, size, alignment, count, flags (`FLAT`: a plain store copies the value; `SCOPE`: it may carry an
environ age; `FLEX`), the union's payload offset, the row's element descriptor, a flexible row's deflexed
descriptor, a structure's or union's component descriptors and the structure's field offsets, and the
mode's spelling. A `REF` descriptor keeps its referent in `elem` and, for the straightening of names,
the `REF` descriptors of the referent's element or fields in `fields`. The backend emits the descriptors
into `.rodata`; the same tables are the collector's layout maps.

**Table-driven routines** (`rt/c/pa68desc.c`), each the generic form of a per-mode helper that E2
generates per unit:

| Routine | E2 equivalent | Semantics |
|---|---|---|
| `pa_init_d(d, p)` | `init_K` | the zero pattern of the mode (D16: blank `CHAR`, rows `[1 : 0]`) |
| `pa_copy_d(d, v, out)` | `copy_K` | a copy with fresh contiguous element storage, recursively; flat modes are stores |
| `pa_scope_d(d, v)` | `scope_K` | the newest environ age among the names, routines and futures inside |
| `pa_assign_d(d, name, v, node)` | `assign_K` | RR 5.2.1.2.b: a non-flexible row name receives the elements after the bounds comparison (under the `bounds` check, D28), through a data-stack temporary; a flexible name a fresh copy; structures field by field |
| `pa_straighten_count_d`, `pa_straighten_fill_d` | `str_K_U_v`, `str_K_U_n` | RR 10.3.2.3 for a value or a name into a transput union: leaves are the constituents, found by descriptor identity after deflexing |

`tests/native/desc_test.c` exercises them from C against hand-written descriptors (`make check-native`):
rows with strides, structures with rows, unions, rows of names, straightening of values and of names.

## Slices S2 to S4: the emitter, the drivers, the corpora

**The emitter** is the module `AMDSYSV` (`src/backend/amdsysv.a68`, `generate_amd64_sysv`; `NATIVE` selects it for the target, see Targets below), selected by
`pa68c --native`; `pa68nc` assembles and links (`cc`, `rt/c/pa68main.o`, `libpa68rt.a`, `libpa68sys.a`),
`pa68nrun` runs, both as `pa68cc`/`pa68crun` do for C. The output is GNU assembly for x86-64 System V
with a comment per routine (`# routine N: kind at unit:line:column`) and per instruction (`# %i op a b c`).

**Values and frames.** Every IR value has a slot in its routine's frame, laid out with the C rules
(`c_size_of`, `c_align_of`, `field_offset`, `union_payload`) so that E2 and E3 agree on every
representation: frames hold `link`, `env`, `d`, `marks[]`, `envs[]`, a `jmp_buf` when the routine is a
jump target, the declaration slots, the value slots and two 48-byte temporaries. `%r12` is the frame base
(the frame of a module or of the program is a `.bss` symbol `pa_gN`), `%rbx` keeps a hidden result
pointer, every other register is scratch and nothing is live across an instruction. Globals and the
descriptors live in `.data.rel.ro` (a position-independent executable has no text relocations).

**Calls** follow the System V classification of `doc/native.md` (`classify`): INTEGER and SSE
eightbytes in registers, `long double` (`LONG REAL`) and aggregates over 16 bytes (rows, routines,
large structures) on the stack, a MEMORY-class result through a hidden pointer; the static link is
the first integer argument after the hidden pointer. Small integers are sign extended into their
registers, bits, booleans and characters zero extended.

**Operations.** Generators call `pa_n_init_storage` with the bound slots in an array on the machine
stack; slices check through `pa_x_check_index`/`pa_x_check_trim` and build trim descriptors in the slot
or on the heap; multi-dimensional displays linearise their rows with `pa_x_linearize`; rowing,
straightening (`pa_straighten_count_d`/`fill_d`), splicing, the fields of a row of structures
(`pa_n_select_row`), unions (tag chains leave at the first match), DPAR units and PAR as inline tasks
around `pa_x_task_push`/`pop`, `DPAR FOR` as a loop, ASYNC as a heap record of the arguments and a thunk
routine `pa_thI` that the future runs (`pa_n_new_fut`), AWAIT through `pa_x_await_run`.

**Holes.** Integral arithmetic through the overflow-aware entry points (`pa_x_add` …, the `pa_x_w…`
forms for 128 bits, results narrower than 64 bits fitted by `pa_x_fit_i`), reals in SSE with the FP8 and
FP4 formats rounded by `pa_x_round_fmt` after every operation and for every constant, `LONG REAL` on the
x87 stack (`fsubrp`, `fdivrp`: AT&T's operand order), complex numbers of every size (SSE for `SHORT`
and binary64 parts, x87 for `LONG`), strings through the runtime core (`pa68rt_stringplus`, …),
enquiries as constants, the system layer through `pa_x_h_…` whose integers are `pa_int` (a 128-bit
operand passes its low limb, a 128-bit result is sign extended). A hole without a native form fails
when elaborated, as under E2.

**The check set** (`--check=…`) reaches the shared runtime through `pa_native_checks` (bit 1 bounds,
bit 2 overflow), a data symbol the program defines and that `pa68entry.c`, `pa68desc.c` and
`pa68native.c` consult in place of the compile-time `PA_CHECK_…` of a C unit (a weak default serves
E2's programs). `rt/c/pa68main.c` is the program unit of every native program: the shared state
(`PA_PROGRAM`), `pa_pos` from the emitted position table (`pa_npos`, `pa_unit_name`) and `main`,
which calls the emitted `pa_native_entry` (the modules, then the program) under `pa_stop_jb`.

**Native-only helpers** (`rt/c/pa68native.c`, prefix `pa_n_`): forms the C backend writes inline —
character rows, row allocation into a slot, the row of booleans of a word, packing, complex powers,
generator storage, the fields of a row of structures, 128-bit conversions and bit masks.

**Status.** The own tests and the corpora (`tests/run`, `tests/transput`, the ga68 testsuite and
MCTS: 649 programs) run natively through `pa68nrun` with the same goldens as E2 and no unexpected
failure (`make check-native-run` for the own tests, part of `check`; `make check-native-corpus` for all
of them). 
## Slice S6: the native stage ladder

`make stage1-native` compiles the stage-1 programs (`pa68c`, `pa68run`, `pa68lex`, `pa68ir`) with the
native backend into `build/stage1-native`; `make check-fixpoint-native` compares, for every source of
the toolchain, the C the natively built compiler emits and the IR dump of the natively built `pa68ir`
with stage 0's (`tests/tools/fixpoint-check.py`, the same tool as `check-fixpoint`). The natively
built tools reproduce stage 0 (see the journal of 2026-11-06 for the run). Small structures of 3, 5,
6 or 7 bytes (and 9 to 15) travel in integer registers as the ABI prescribes: the emitter loads them
with an over-read and stores exactly their bytes through a temporary, which the compiler's own
sources exercised first. The native tools run unoptimised memory-to-memory code: a few times slower
than the stage-0 tools (`ga68 -O1`), see the journal.

## The differential beyond the goldens

The corpora carry no expected outputs: the goldens of `check-c` and `check-native-corpus` fix the exit
status and an empty standard error, and the own tests their standard output. `make check-diff-native`
runs every program (own tests and both corpora, minus the allow lists) under `pa68crun` and `pa68nrun`
with the same options and compares the exit status, the standard output and the standard error (file
names reduced to basenames), once as the harness runs them and once more with `--check=overflow`
(`tests/tools/diff-check.py`, spec 10.7). `make check-diff-engines` puts the reference interpreter
first and compares all three engines. The first runs (2026-11-07, 546 programs) found no difference
between the engines except `argv (1)`, which names the executable (`tests/c/diff-allow.txt`).

## The collector (G)

Milestone C exits with the precise collector of `plan/g_design.md` (decisions D34, D35; the heap
representation is in `doc/cabi.md`). The emitter's part: every frame carries the collector's dynamic link
(offset 24) and its frame map (offset 32, `pa_mapN`: the declaration and value slots whose mode may hold
a pointer, each with its descriptor, plus the scratch areas as conservative words); the prologue links
the frame into `pa_gc_frame_top`, the epilogue unlinks it, and a `setjmp` dispatch after a non-local
jump restores the chain. Before every instruction that may allocate the code polls `pa_gc_pending` and
calls `pa_x_collect` (`rt/c/pa68main.c`), which scans the chain, the module and program frames
(`pa_native_globals`) and the data stack, and lets the collector scan the registered ranges and sweep.
Allocations name their layout: generators, fresh rows, descriptors of names, future results and copies
pass the descriptor of what they allocate (`pa_x_heap_d`, `pa_x_new_row_d`, `pa_n_row_d_into`); the
`ASYNC` argument record and the future record are scanned as words.

`make check-native` runs the collector's unit test from C (`tests/native/gc_test.c`: layouts, interior
pointers, marking by descriptor, the sweep, registered roots, the pending flag, churn). `make check-gc`
runs the memory tests of spec 10.6 (`tests/gc/*.a68`: closures retaining environments, names into rows
and structures, flexible rows, jumps out of and into activations, futures, unions and structures of names)
natively with a collection after every allocation (`PA68_GC=stress`) and checks the churn program's peak
heap through `tests/tools/gc-check.py`.

## Targets

Platform specific parts carry the name of what they implement and are selected through a target
description (decision D36). `src/backend/targets.a68` (module `TARGETS`; the type `Target` folds to the same bold word, so the module is the plural) describes a target by its GNU
triple, the emitter that serves it and the constants the emitter needs (pointer size, the C library's
`jmp_buf` size laid into frames, the section of relocated pointer tables, the `setjmp` symbol, the
stack note). Emitter modules are named by instruction set and calling convention: `AMDSYSV`
(`src/backend/amdsysv.a68`, `generate_amd64_sysv`) is x86-64 System V for the GNU assembler on ELF;
bold words carry no digits under ga68, so AMD64 is spelled `AMD`. Module `NATIVE` (`generate_native`)
dispatches on the target's emitter. `pa68c --target=T` and `pa68nc --target=T` select a target by its
triple (the default is the host, `PA68_TARGET` in the Makefile); `pa68nc` holds the assembler and
linker commands per target. The Rust system layer `rt/sys` is the per-OS part of the runtime, and the
collector's address width is a named target constant. A port adds a `Target`, an emitter module, an
alternative in `NATIVE`, a case in `pa68nc`, and `cfg` branches in the system layer.

| Target | Emitter | Status |
|---|---|---|
| `x86_64-linux-gnu` | `AMDSYSV` | the corpora, the stage ladder and the collector (2026-11-07) |

## Slice S5: debugging information

The assembly carries a DWARF line table and call frame information. Every unit is a `.file`, and every
instruction with a source node gets a `.loc unit line column`, so `gdb` breaks at source lines of the
program and of the prelude and `addr2line` resolves addresses to them. Every routine, thunk and the
entry are `.cfi_startproc`/`.cfi_endproc` regions with the frame pointer as the canonical frame address
and the saved `%rbp`, `%r12` and `%rbx` recorded, so backtraces unwind through native frames and
through the runtime's C frames alike. Routine symbols carry the source identifier where there is one
(`pa_r1668_work`: the routine's number, then the identifier reduced to letters, digits and underscores),
modules their name; internal labels are assembler-local (`.L…`), so a debugger names a frame after its
routine. `make check-dwarf` (`tests/tools/dwarf-check.py`) compiles a program, counts the line table's
entries for its source and the frame entries, and lets `gdb` stop at a source line and print the frame:
the routine's name and `file:line` must match.

The slices S1 to S6 and the collector are complete: Milestone C.
