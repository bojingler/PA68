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
large structures) on the stack, each at eight bytes or, when its type is aligned at sixteen (a 128-bit integer,
a `long double`, a structure holding one), at sixteen; a MEMORY-class result through a hidden pointer; the static
link is the first integer argument after the hidden pointer. A result of two eightbytes has each in the next
register of its class, `%rax` then `%rdx` and `%xmm0` then `%xmm1`, the classes counting apart; a structure that is
one long double comes on the x87 stack (the module `CABI`, `src/backend/cabi.a68`, has the layout and the
classification, which the reference interpreter uses for its calls of C functions too). A result of 3, 5 to 7 or
9 to 15 bytes is taken out of the registers through sixteen bytes of scratch, the routine's own or, in the thunk
of a task, the thunk's (X53: until then the thunk used the creating routine's offset in its own small frame). Small integers are sign extended into their
registers, bits, booleans and characters zero extended.

**Operations.** Generators call `pa_n_init_storage` with the bound slots in an array on the machine
stack and with their node (a row that cannot be had is refused there before any storage is taken, X86:
`doc/cabi.md`, "Storage"; the count of a `DPAR FOR` comes from `pa_x_loop_count`, a text `n` times asks
`pa_n_times_room` first, a number laid out in a width `pa_x_width_room`); the upper bound of a trim is
worked out in line (`subq`, `addq`, a `jo` behind each) and, where a step leaves the integers, exactly by
`pa_x_trim_up` behind the slice (the difference of a trim without elements may be beyond the integers
while the bound is not); the number of elements of a dimension is none where the upper bound is less
than the lower one, decided by the flags of the subtraction (`leaq 1(%rax), %rax` keeps them), never by
the sign of `u - l + 1`, which is the sign of nothing where the difference wrapped; slices check through `pa_x_check_index`/`pa_x_check_trim` and build trim descriptors in the slot
or on the heap; multi-dimensional displays linearise their rows with `pa_x_linearize`; rowing,
straightening (`pa_straighten_count_d`/`fill_d`), splicing, the fields of a row of structures
(`pa_n_select_row`), unions (tag chains leave at the first match), PAR as inline tasks around
`pa_x_task_push`/`pop`. The deterministic constructs go to the runtime's pool (`rt/c/pa68par.c`, `doc/cabi.md`):
a DPAR unit, a DPAR FOR body and an ASYNC clause each get a heap record of their captured values and a thunk
routine `pa_thI (pa_task *)` that copies the record into its frame, calls the body with the task's environ
(the control value `56(%rbx)` first for a DPAR FOR body) and stores the value where the task says (a fresh
heap cell for a future); the units are `pa_x_spawn`ed into the group of their DPAR (its pointer in the
scratch area at 96) and joined at the `dpar` instruction, a `DPAR FOR` fills a `pa_dpar_for_args` record in
the scratch area and calls `pa_x_dpar_for`, ASYNC calls `pa_n_new_fut`, AWAIT `pa_x_await_run`. The
thread-local runtime state (`pa_gc_frame_top`, `pa_ds_top`, `pa_env_counter`, `pa_task_path_len`) is
addressed as `%fs:name@tpoff`.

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

`make stage1` compiles the stage-1 programs (`pa68c`, `pa68run`, `pa68lex`, `pa68ir`) with the
native backend into `build/stage1` (the default ladder since D50; `stage1-c` is the C path); `make check-fixpoint` compares, for every source of
the toolchain, the C the natively built compiler emits and the IR dump of the natively built `pa68ir`
with stage 0's (`tests/tools/fixpoint-check.py`, the same tool as `check-fixpoint-c`). The natively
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
calls `pa_x_collect` (`rt/c/pa68main.c`), which stops the other workers at their polls or parks
(`pa_x_stop_world`, `doc/cabi.md`), scans the pool's live task records, every worker's chain and data stack,
the module and program frames (`pa_native_globals`), and lets the collector scan the registered ranges and
sweep. A loop whose body never allocates polls at its head (`allocates_between`), so a request from another
worker is not held up by it. A routine that calls routines polls where it is entered, after its frame is
linked and its slots hold the parameters or zero (X28): calls are cancellation points (Foundation 8.6), and a
task in a recursion without a loop or a generator had no poll at all, so it could not be cancelled and a
collector waited for its worker for as long as the recursion ran (`tests/run/fail_cancel_rec.a68`,
`tests/gc/recpoll.a68`; a recursion of 330 million calls takes what it took, 1.5 s). Every cycle of calls
passes the entry of a routine that calls; a routine that calls nothing ends soon or loops. The C backend
polls for a cancellation at the same place.
A routine in which no collection can come has a *bare frame* (X21, `bare` in `emit_chunk`): every instruction is
of a kind that neither allocates nor polls, calls no compiled code, starts no task and lets no other constituent
run (`bare_op`); it has no loop and no jump lands in it; and the holes it holds are operations of the plain modes
(`bare_hole`: `INT`, `REAL`, `BITS`, `BOOL`, `CHAR`, `COMPL`), expanded in place or through a helper of the runtime.
The allocator never collects (it raises `pa_gc_pending`), and the core compiled through C polls for a cancellation
only (`pa_x_cancel_poll`), so nothing such a routine reaches can start a collection, and the collector of another
worker waits for this worker's next poll, which lies after the routine's return. Its frame is not linked into
`pa_gc_frame_top`, its map is not consulted, and only its header and declaration slots are zeroed. Whoever adds
an instruction or a hole that may poll or run compiled code keeps it out of `bare_op` and `bare_hole`:
`tests/tools/frames-check.py` asserts on the native text of `tests/gc/bare.a68` which routines are bare and which
are not (`make check-gc`); the values a program prints do not show a routine wrongly bare.
Allocations name their layout: generators, fresh rows, descriptors of names, future results and copies
pass the descriptor of what they allocate (`pa_x_heap_d`, `pa_x_new_row_d`, `pa_n_row_d_into`); the
argument records of tasks and the task records are scanned as words.

`make check-native` runs the collector's unit test from C (`tests/native/gc_test.c`: layouts, interior
pointers, marking by descriptor, the sweep, registered roots, the pending flag, churn). `make check-gc`
runs the memory tests of spec 10.6 (`tests/gc/*.a68`: closures retaining environments, names into rows
and structures, flexible rows, jumps out of and into activations, futures, unions and structures of names)
natively with a collection after every allocation (`PA68_GC=stress`) and checks the churn program's peak
heap through `tests/tools/gc-check.py`.

A marked block whose elements hold no pointer is passed over whole (X80): its descriptor is of a plain value, or
of a structure or a union of such. Until then the collector walked every element of every marked block that has
a descriptor, and a row of eight million reals was eight million steps that found nothing: 12 ms for each such
row at every collection, with the world stopped. Three live rows of 64 MB made a collection 36 ms; it takes
1.8 ms. That was most of the time of a parallel map, whose workers make garbage faster than one thread marked:
a round over eight million reals at 16 workers (the plain loop takes 32 ms):

| a round of 8 million elements, 16 workers | before | X80 | X81 | X82 |
|---|---|---|---|---|
| `DPAR FOR i TO n DO a[i] * 2.0 + 1.0 OD`, `a` a row value | 8.2 ms | 3.3 ms | 3.3 ms | 3.3 ms |
| the same, `a` a row variable (copied when the loop took it, lent since X82) | 16.0 ms | 7.8 ms | 5.1 ms | 3.3 ms |
| `map_real (a, f)` of the library (the row was copied at the call, lent since X83: 4.0 ms) | 17.8 ms | 8.2 ms | 5.8 ms | 5.8 ms |
| `sum_real (a)` of the library (the loop that sums: 24 ms; since X83: 6.2 ms; since X85, with the tree elaborated by a loop and larger tasks: 1.5 ms, `doc/libraries.md`) | 18.5 ms | 13.0 ms | 8.4 ms | 8.4 ms |

(These figures were taken with a runtime that left the upper halves of the vector registers in use; with
them cleared the first line is 2.2 ms: "The upper halves of the vector registers" below.)

What was left of a map was the call of the routine for every element: a body holds a routine named outside
it as a value, and a call of a routine value was not copied in place (a direct call in its stead gained
nothing, measured on an edited native text: the cost is the frame of the routine called). Since X84 the
optimiser knows the routine where the body is made, and copies the library's `map_real` for the routine a
call gives it (`doc/ir.md`). With the runtime of X87 and the library of X85, one table:

| a round of 8 million elements, ns an element at one worker (ms a round at 16) | before | X84 |
|---|---|---|
| `DPAR FOR i TO n DO a[i] * 2.0 + 1.0 OD` | 2.4 (2.1 ms) | 2.5 (2.1 ms) |
| `PURE PROC f = (REAL x) REAL: x * 2.0 + 1.0; ... DPAR FOR i TO n DO f (a[i]) OD` | 4.6 (3.3 ms) | 2.4 (2.1 ms) |
| `map_real (a, f)` of the library | 4.7 (3.3 ms) | 2.5 (2.0 ms) |
| `map_real (a, f)` in a program that gives `map_real` forty routines, `f` the first of them | 4.7 (3.3 ms) | 2.5 (2.1 ms) |
| the same, `f` the last of the forty: the copies of `map_real` have reached their bound | 4.7 (3.4 ms) | 4.6 (3.4 ms) |
| `PURE PROC doubled = ([] REAL r) [] REAL: map_real (r, f); ... doubled (a)`: the short routine is put in place, and the call it brings asks for no copy | 4.7 (3.4 ms) | 4.7 (3.3 ms) |
| `reduce_real (a, plus, 0.0)` (the routine goes to the routines of the tree, not to a body: no copy) | 4.8 (4.3 ms) | 4.8 (4.2 ms) |

(The runs of the two builds were interleaved and the least of nine counts. The first and the last three lines,
which X84 does not touch, show what two measurements of one thing differ by.) The copies of one routine may add a
thousand instructions to a compilation (`inline-growth`); a copy of `map_real` weighs 34, so the first 29
routines a program gives it, in the order of the text, have their copy and a later one is the call it
was. A program that asks for more pays for what the bound leaves: twelve routines given a hundred routines
each get 31 copies each and compile and run natively in 1.4 s where they took 0.9 s without copies (2.7 s with
a copy for every call) and through C in 7.5 s (3.9 s; 18.4 s); a routine that asks for a copy for every word
over its eight routine parameters gets ten (it had 19 680, and 11 GB).

Since X90 what a routine was given stays known where the routine is put in place, and a routine is copied for a
routine parameter that it calls itself or gives on, where the routine given is simple (`doc/ir.md`). A map through
a short routine (`PURE PROC doubled = ([] REAL r) [] REAL: map_real (r, f)`) takes 2.9 ns an element at one worker
over eight million reals (5.2 until then, where the call that `doubled` brought was the call of `map_real` as it
stands) and 0.22 at 16 workers (0.38); a short routine that calls the routine it is given, called in a loop
(`both (t, a[i], plus)`), 2.6 ns a call (7.8). A reduction of the library with a routine that is known at the call
is a chain of copies with the routine in place, and takes what it takes with the operation written into the
library in the routine's place:

| a reduction with a routine known at the call | 1 | 2 | 4 | 8 | 16 | 17 | 32 elements, ns a call | 1024 | 8000 | 16 384 | 10^6 | 8 x 10^6 elements, ns an element |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one worker, until X90 | 9.4 | 13.9 | 22.5 | 63.4 | 133 | 171 | 227 | 4.75 | 5.30 | 5.25 | 5.30 | 5.34 |
| one worker | 9.1 | 10.3 | 13.4 | 39.4 | 90.6 | 116 | 134 | 2.05 | 2.40 | 2.52 | 2.70 | 2.69 |
| the operation written into the library in the routine's place | 10.0 | 11.2 | 14.4 | 43.0 | 95.5 | 117 | 137 | 2.02 | 2.49 | 2.63 | 2.77 | 2.87 |
| 4 workers, until X90 | 8.9 | 13.8 | 22.6 | 62.0 | 134 | 158 | 219 | 4.91 | 2.57 | 1.81 | 1.46 | 1.47 |
| 4 workers | 9.0 | 10.3 | 13.4 | 39.1 | 87.2 | 112 | 139 | 2.01 | 1.48 | 1.72 | 0.86 | 0.83 |
| 16 workers, until X90 | 9.0 | 13.8 | 22.4 | 62.0 | 139 | 162 | 225 | 4.89 | 2.79 | 2.60 | 0.55 | 0.45 |
| 16 workers | 9.4 | 10.6 | 13.8 | 40.7 | 86.7 | 112 | 136 | 2.07 | 2.25 | 1.84 | 0.40 | 0.30 |

(Each line the least of seven turns in one process, the builds side by side.) What the routine given is decides
where it stands in place (`doc/ir.md`: a light routine everywhere, a simple one in the loop, any other nowhere),
so that no row is slower than it was:

| the routine given (one worker; until X90 / now) | 1 | 2 | 4 | 8 | 16 | 17 | 32 elements, ns a call | 64 | 1024 elements, ns an element |
|---|---|---|---|---|---|---|---|---|---|
| `x + y` (light) | 8.8 / 8.9 | 13.8 / 11.9 | 23.0 / 14.8 | 56.5 / 34.8 | 119 / 77.5 | 162 / 115 | 220 / 136 | 5.79 / 3.07 | 4.89 / 2.03 |
| `x * 0.5 + y * 0.25` (light) | 8.9 / 8.9 | 15.3 / 12.2 | 28.6 / 18.2 | 70.1 / 45.0 | 155 / 101 | 187 / 142 | 269 / 178 | 7.38 / 4.37 | 6.49 / 3.35 |
| a formula over five outer values (light) | 9.0 / 8.8 | 18.3 / 16.2 | 41.5 / 25.3 | 107 / 76.0 | 235 / 169 | 236 / 197 | 374 / 297 | 11.1 / 8.05 | 9.87 / 6.87 |
| the larger of two (a slot) | 9.0 / 8.9 | 12.5 / 12.5 | 24.1 / 22.0 | 59.8 / 59.9 | 130 / 129 | 152 / 129 | 212 / 152 | 5.78 / 3.39 | 4.75 / 2.21 |
| a choice of two formulas (a slot) | 8.8 / 8.9 | 15.3 / 14.2 | 25.9 / 25.8 | 61.8 / 59.0 | 137 / 128 | 174 / 154 | 241 / 187 | 6.44 / 4.48 | 5.58 / 3.32 |
| two identities and a choice (three slots) | 9.1 / 8.9 | 22.5 / 22.7 | 60.8 / 60.3 | 134 / 128 | 297 / 279 | 335 / 298 | 532 / 458 | 16.1 / 13.5 | 15.2 / 11.9 |
| a row of its own (no copy) | 9.2 / 9.3 | 35.7 / 35.2 | 80.3 / 75.2 | 157 / 160 | 333 / 322 | 419 / 429 | 705 / 737 | 22.6 / 24.5 | 22.1 / 20.6 |

The copy of the tree written out is what a short row enters, and its prologue is the routine's: the same vector
stores and words cleared, no string store (`tests/tools/treecost-check.py` reads them; the frame of the copy for
`x + y` has the routine's 656 bytes, that for a routine of five values 880, none of them cleared: the tree's frame
is cleared selectively). Two things
had to be so for that. A routine with a slot or a value that may hold a pointer is not put in place there: every
place it stands in is cleared at every call (the copy for the larger of two reals had a string store in its
prologue: 17 ns for a row of one element where the routine takes 9). And the call of a copy observes no environ:
the call is a closure made at the call, and the emitter gave every routine that holds a closure an environ of
its own, a new age and the mark of the data stack where it is entered and the mark again where it is left (nine
instructions, four of them on thread-local words: a nanosecond of the nine that a reduction of one element
takes, at every node of a tree of at most sixteen). A closure of primal scope whose static link is a frame
further up reads nothing of the environ of the routine that makes it, neither its age nor its frame, and no
longer counts; a closure over the frame of its maker counts as before.

What the prologue of a copy clears is not always what its routine's clears (the review of X90 measured both
cases). In a loop of a copy the routine given stands in place whatever it is, as a routine named in a loop does
anywhere, and its slots and values that may point are cleared at every call of the copy, reached or not: a
routine with a loop that runs no turn, given a routine of six `whole` calls, takes 9.0 ns a call where it took
3.7 (frame 1536 bytes and 55 words cleared for 736 and none); from one turn on the two are the same (725 ns
for 716), because a call clears the frame of the routine called. And a frame that is cleared whole (its values
that may point are at least half its value area) clears the values of a light routine too and grows by them
across the step at 512 bytes, below which the prologue writes vector stores and above which a string store: a
routine of 448 bytes with a light routine in place three times has a copy of 528 bytes and takes 15.5 ns a call
for 12.4; one of 528 bytes, which had the string store, has a copy of 592 that is cleared selectively and takes
8.1 for 19.8. Both are the emitter's, and the step is the next item of the roadmap. Beside the calls of copies such closures
are those of a module's routine where an access clause invokes it, of a C routine taken as a value, and of the
units of a format text that need nothing of the routine they stand in: a routine that holds only these takes no
environ either (the routine of a particular program that does nothing but invoke its modules, for one).
The copies of one routine may add a thousand instructions, or four copies where the routine weighs no more than
that: the loop of the reductions weighs 481, so a compilation can give `reduce_real` four routines for reals and
four for integers before a fifth is a call in the loop (the tree of at most sixteen elements, which weighs 95, has
ten). The compiler's own text changes with X90 (short routines that take routines stand in place with them, and
fewer routines take an environ: 0.3 per cent more text through C, 0.2 natively); its time to compile itself with
the optimiser does not.

The report of `PA68_GC=verbose` says how many elements the collections walked one by one, and
`gc-check.py --max-walked` bounds that number for `tests/gc/large.a68` (129 now, 18 million before; no output
shows the difference, and on a loaded machine no time does). `tests/gc/rows_of.a68` has the rows that must be walked: of names, of rows,
of structures with a name and a row in later fields, of unions, of futures, of routines over values of their own.

A collection reads the near end of every data stack word by word, and until X81 the elements of every local row
lay there: a row of eight million reals declared in a program was eight million words read at every collection,
10 ms. The elements of a local row that hold no pointer lie at the far end of the data stack now (`doc/cabi.md`,
"Storage"), which no collection reads: the third column above, where the row is a variable. The report says how
many words of data stacks the collections read, and `gc-check.py --max-stack-words` bounds the number for
`tests/gc/far_large.a68` (three local rows of a million elements: 1092 words in 13 collections, 52 million
before). `tests/native/ds_test.c` tries the two ends against a model (`make check-native`), and
`tests/gc/far_rows.a68` has the shapes of programs: ranges that come and go, a recursion, a jump out of routines
that hold rows, the bodies of parallel loops, constituents that take turns, and the local rows that must stay
where a collection reads them.

## Targets

Platform specific parts carry the name of what they implement and are selected through a target
description (decision D36). `src/backend/targets.a68` (module `TARGETS`; the type `Target` folds to the same bold word, so the module is the plural) describes a target by its GNU
triple, the emitter that serves it and the constants the emitter needs (pointer size, the C library's
`jmp_buf` size laid into frames, the section of relocated pointer tables, the `setjmp` symbol, the
stack note). Emitter modules are named by instruction set and calling convention: `AMDSYSV`
(`src/backend/amdsysv.a68`, `generate_amd64_sysv`) is x86-64 System V for the GNU assembler on ELF;
bold words carry no digits under ga68, so AMD64 is spelled `AMD`. Module `NATIVE` (`generate_native_pic`,
for a whole program and for an attempt of a session; the text comes by its name, `HELDTEXT`)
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

## WP X: the optimiser and the native code (slices X1 to X3)

Milestone E (Foundation §11.5, `plan/x_design.md`) starts from measurements: the natively built
`pa68c` compiled `src/driver/pa68skel.a68` with the 28 modules in 17 s against 5.5 s for the C
backend's build and 2.5 s for ga68's; a gdb sampling profile put the time in the emitted code itself
(the parser's `prio_of`, the mode table's `resolve`/`canonical`/`intern_row`), not in the runtime or
the collector. Two layers answer it.

**The IR optimiser** (`src/ir/opt.a68`, module `OPT`, `pa68c --opt`, `pa68run --opt`, `pa68ir --opt`)
rewrites the typed IR before any engine sees it and leaves the operation set unchanged, so the
reference interpreter, the C backend and the native backend all run the optimised program and the
differential with `--variant=--opt` (`make check-opt-corpus`) checks the rewrites against all three
at once; `verify` runs over the result (`make check-opt`, `tests/opt/*.ir` goldens of optimised
dumps). Per routine: basic blocks and dominators; slots a nested routine stores into are *captured*,
every other slot is private to its activation; loads are forwarded within a block (store-to-load and
load-to-load) and a private slot with a single store whose block dominates the load is promoted to
the stored value, except in routines a nonlocal `jump` enters (the C backend keeps values in C locals
across the `longjmp`); unused pure values (`const`, `ld`, coercions, loop arithmetic, comparisons of
plain values) and stores to slots no load reaches are deleted to a fixpoint, which also drops the
standard prelude's unused declarations (the unit of a small program shrinks from 3443 to 440
instructions); `enter`/`leave` pairs whose own body contains no `loc`, `closure` or task start are
elided and the labels' depths recomputed; a `brfalse` of a conjunction of pure conditions (comparisons,
boolean connectives, field selections) becomes one `brfalse` per condition, so a condition ladder stops
at its first false member; a compaction renumbers the instructions and
remaps every operand through one visitor over the operand shape of each operation
(`remap_operands` of the `IR` module, shared with the emitter and the verifier). Value lists in the extra row are unshared first
(several generators of one declaration share their bound list). The pass costs nothing measurable
on the compiler's own sources and shrinks the C text by 10 %.

**The native code** (slices X2 and X3, `AMDSYSV`): integral `+ - *`, `OVER`, `MOD`, monadic `-` and
`ABS` of up to 64 bits are inline (`jo` to a failure only under the overflow check, otherwise
wrap-around; shorter sizes sign extend and, under the check, prove the fit as `pa_fit_i` does;
`OVER`/`MOD` keep `pa_over`/`pa_mod`'s zero and -1 cases and skip them for a constant divisor);
constants are immediates; comparisons, `loop-test` and `loop-more` whose only use is the following
`brfalse` become compare-and-branch pairs, a constant `by` reduces the loop test to one comparison;
`ld`/`st` of the own frame address it directly; a load whose uses all follow in its block before any
store to the slot has no value slot and reads the declaration slot (`fused_ld`), a value whose only
use is the following store is computed into that slot (`fused_st`), a field of a structure value whose
uses follow in its block is read inside the structure's storage (`fused_sel`); a dereference of a flat
structure whose uses are all field selections, with nothing between that could change the referent and
no branch entering or leaving the span, is not copied: the fields are read through the name, whose
pointer the instruction loads into `%r13` or `%r14` (two bases per instruction, kept across a block;
the routines that use them save the registers; a base the instruction lacks goes into the register whose base it does
not need, since evicting a needed one makes two operands read through one base, `tests/run/bases.a68`); a slice of a row value with subscripts only that yields a flat
structure without names keeps the element's address in its slot and serves its field selections the same way; the subscript path keeps
the descriptor in a register; subnames and generators skip the
NIL check; the subscript check is inline (`pa_check_index`'s comparisons, absent under
`--check=no-bounds`); the collector's poll stands only before instructions that may allocate
(`may_allocate_instr`: by the modes `deref`, `assign`, `select`, `slice`, `widen` work on, and the
hole's family); the prologue zeroes the header and declaration slots whole and of the value area
only the slots the frame map names.

| Yardstick | E2 (gcc -O1) | E3 before | E3 after X1 | after X4 (first part) |
|---|---|---|---|---|
| `pa68c` compiling `pa68skel.a68` with the 28 modules | 5.0 s | 17.1 s | 14.1 s | 9.2 s |
| 20 000 linear scans over 2 000 structures (`prio_of`) | 0.10 s | 0.56 s | 0.33 s | 0.10 s |
| 30 M iterations of `s +:= LENG (a[j] * 2 - j)` | 0.09 s | 0.31 s | 0.25 s | 0.10 s |

Every build reproduces stage 0's C text; the corpora, the E2 versus E3 differential (with the
overflow variant), the three-engine differential with the optimiser variant, the collector's stress
tests and the native fixpoint hold.

**Processor facts and measuring in (X7, decision D45).** The target carries a processor record (`TARGETS`, `Cpu`):
cache line and cache sizes, the prefetch hint with its distance and the memory latency, the alignment of loop heads,
and the inliner's budget, depth and growth bound. `pa68c --cpu=NAME` selects a record (`generic`, `zen5`),
`--tune=ITEM,...` changes single facts (`prefetch`, `no-prefetch`, `prefetch=HINT`, `distance=N`, `latency=N`,
`loop-align=N`, `inline-budget=N`, `inline-depth=N`, `inline-growth=N`). The emitter aligns loop heads, emits the
prefetch hint at the element latency-over-body-length iterations ahead when the hint is on, and prefers 32-bit
immediates. `tests/tools/ab-check.py` (`make ab`) measures one program under several settings; `pa68tune`
(`make tune`, `TUNE_BIG=1` adds the compiler itself) measures the knobs in on the machine at hand over the
workloads of `tests/tune` and writes `build/stage0/cpu.tune`, which `pa68nc` and `pa68cc` prepend to every compile.
On the development machine the compiler is fastest with a budget of 40 and bounded growth (`plan/x_design.md`
has the tables); prefetch hints lose on every sequential workload tried. An integral or boolean result whose only use is the instruction that follows stays in `rax` (X8; measured without
effect on time, kept for the smaller code). The text is produced in one chunk per routine (local labels carry the
routine's number) and a tail, joined in routine order (X9). The chunk of a routine is the value of a `PURE PROC`
(`emit_chunk`) run by a deterministic loop, `[] RoutineText chunks = DPAR FOR r TO nr DO emit_chunk (r) OD`:
its free dependencies are the unit's rows, the prepass rows as values and the mode facts as rows (canonical index,
kind, size, alignment, flatness, scope, classification, field offsets, deflexed and payload modes), computed once
after the mode table is closed; the table itself is read before the loop only. The runtime runs the bodies in
parallel once it has workers (R0); the neutraliser runs the loop serially under ga68. The optimiser's inliner (X5, `doc/ir.md`) removes the activations of the
small routines the compiler calls millions of times (`cm`, `canonical`, `kind`): 8.8 → 8.1 s. The collector's
allowance between collections is two live heaps (`PA68_GC=growth=N`, `doc/cabi.md`): 35 collections instead of 69
over a compiler run, 7.9 s. The stage-1 builds take the optimised IR (`PA68_OPT`, `--opt` by default). Every operand
text of a line is given to `line` as a display of pieces, `line (("        movq ", val (a), ", %rax"))`, which `emit` appends
in place: no concatenation per line (X11; one native emission of the interpreter allocated 7.5 million short strings before). The
address of the emitter is formed by `val`/`addr`, which know the indirect values; a hand-formed `value_off + k`
once read the high eightbyte of a 128-bit field past the frame instead of the base register. One sum of that kind
is the emitter's own: a selection from a structure value has no storage where it can lie inside its operand's
(`fused_sel`), and its place is the operand's place plus the field's offset. That holds only for an operand with a
place in the frame: a selection from a field that is itself read through a base copies its field out (X73; until
then the field of a field of an element of a row value read the frame at the field's offset). The harness scripts `pa68nc` and `pa68cc` run the compiler through
`$PA68_TOOL_WRAP` when it is set (a backtrace or memory-checker wrapper for whole harness runs). Next: the
same fusion for slices of row values, register homes for scalars, the collector's thresholds.

## The routines a program needs (X78)

A program is compiled with every routine of every unit it is given, the standard prelude's 1800 among them, and a
program of one line calls 55 of them. `needed_routines` (`src/ir/ir.a68`) finds the routines a program needs: the
units' own (the program, the modules: the engine elaborates them), and those a needed routine refers to: it
spawns them or runs them beside each other, it uses the routine value made of them otherwise than by storing it
into a slot, or it stores that value into a slot that a needed routine loads. The declaration of a routine stores
it into a slot of its range, and what no needed routine loads from there is never called, whoever else would
have called it (a routine that calls itself, two that call each other, one that only such a routine calls).

The native emitter writes a body for the needed routines only. Of another, the name stands before two
instructions that report the failure `implementation` at the routine's place: a routine value is made of every
declared routine where its declaration is elaborated, so the name must exist, and a compiler that left a
routine out wrongly says so at the first call. The C emitter has left out what nothing refers to since long; it
now counts a slot as read where a needed routine loads it, which is the same rule. In a session
(position-independent mode) every routine is needed: what is declared there is used by later inputs. The runtime
core is used from outside its text too, but by a known door: the routines it exports are where its needs begin
(X96, "What a start costs" below).

For a program of one line (`print`):

| | before | now |
|---|---|---|
| routines with a body in the native text | 1809 | 55 |
| the native text | 12.3 MB | 3.7 MB |
| `pa68c --native` (the compiler built by the bootstrap compiler) | 1.22 s, 2.9 GB | 0.75 s, 1.8 GB |
| compiled and run natively (`pa68nrun`) | 1.5 s | 0.9 s |
| routines with a body in the C text | 205 | 55 |
| the C text | 1.9 MB | 0.9 MB |
| compiled and run through C (`pa68crun`) | 4.2 s | 1.5 s |

The start of the program stayed where it was, and not for the reasons given here at the time (the prelude
elaborated whole, a routine value stored for every declaration: 0.06 ms together): see "What a start costs"
below. `tests/run/needs.a68` uses routines in every way a program can and
declares others that nothing needs; `tests/tools/needs-check.py` (in `make check-gc`) reads from the native text
which of them have a body, and bounds the number of bodies in the two texts of a program of one line.

## What a start costs (X96)

A program that prints one line took 2.50 ms from its start to its end, with 1756 page faults; a C program that
does nothing takes 0.21 ms with 58 (the least of 2000 starts each, the programs of before and of now started in
turns; the runtime's workers not started: a program without tasks starts none). Stamps behind every step of the
start (`plan/scratch/x96/bench`: a `pa68main.c` with a stamp behind every step and a core with one behind every
unit; the median of 300 starts) said where it went:

| step | before: µs | page faults | now: µs | page faults |
|---|---|---|---|---|
| the runtime is set up (data stack, collector, pool) | 45 | 14 | 41 | 13 |
| the runtime core: its copy of the standard prelude is elaborated | 778 | 940 | | |
| the runtime core: REALMATH is elaborated | 1102 | 334 | 430 | 546 |
| the runtime core: NUMTEXT is elaborated | 202 | 0 | 2 | 0 |
| the runtime core: its other units | 5 | 1 | 9 | 2 |
| the program's own units are elaborated and run | 293 | 322 | 172 | 153 |
| the output is written, the collector reports | 5 | 1 | 11 | 3 |
| `main`, in all | 2433 | 1612 | 673 | 718 |

(Before `main` the loader and the C library take 149 page faults, 146 now, and with the end of the process 0.4 ms,
of which the C program's 0.2 ms are the system's. REALMATH's page faults went up because it is now the first to
take storage: see what is left, below.) So 2.1 ms of a start was the runtime core's, before the first
instruction of the program, and what the X78 section had named was small: the 1773 routine values and 1887 stores
of the program's own prelude take 0.06 ms, the relocations of the whole executable 7 µs (35 000 cycles of the
loader), and lazy binding or stripping change nothing. Four things were behind the table, and each is gone:

- **Constants summed at every start.** REALMATH decides its hard cases in fixed-point numbers of 400 bits and
  reduces arguments with pi to 1400 bits; the three numbers it needs (pi, artanh 1/3, artanh 1/9) were summed
  from their series in `BIGNUM`'s arithmetic whenever the module was elaborated, a number allocated at every
  step. They are written out in the module now, as rows of limbs between two marks, by
  `rt/core/gen_realconsts.py` (`make realconsts`; `make check-generated` compares), which is the module's series
  in Python's integers: the rows are limb for limb what the series gave, on the bootstrap compiler's host and
  on PA/68's (a scratch program printed them from the build before and from this one, on four hosts:
  `plan/scratch/x96/limbs`), so no result of the slow path moves. `tests/tools/realconsts-check.py` asks with
  other formulas whether they are the numbers meant, and holds the hashes of their limbs; `tests/fp/slowconsts.a68`
  and `slowpath.a68` are goldens that the build before wrote. The 149 denotations cost a compilation of the
  module nothing that can be measured (0.67 s before and after under the bootstrap compiler).
- **A copy of the standard prelude nobody used.** The core is compiled with the prelude as its first unit, and
  its start elaborated every unit: the platform record read from the system (0.40 ms, 512 page faults), three
  standard files opened (0.10 ms, 137), a routine value for each of the prelude's routines (0.20 ms, 291), for
  a copy of which the core's own routines apply nothing (every program elaborates its own). See the rule below.
- **An infinity found by doubling.** NUMTEXT made the largest real twice by 16384 products; by squaring it is
  fourteen.
- **The platform record read through the prelude's files.** Seventeen small files of `/sys`, each through a read
  buffer of 64 KiB from the heap, cleared by hand (17 page faults a file): 0.40 ms in the core's copy and 0.24
  in the program's. The runtime reads the files now (`rt/c/pa68platform.c`: no storage, a file's first line byte
  by byte), once a process, at the first asking, and answers the hole `platform item`; the prelude declares the
  record as the value it was (`doc/libraries.md`). Every engine asks the same routine, the reference interpreter
  through `FOREIGNCALLS`. About 30 µs of a start.

**What a runtime core holds and elaborates.** `pa68c --runtime` writes the C text of a core from the units given
and the module of the core, whose routines declared under an identifier are exported (`pa68rt_<identifier>`).
Those routines are where the needs begin (the liveness of `src/backend/cgen.a68`): a routine is needed as in a
program; a *unit* is needed when a needed routine is declared in it (its frame is that routine's static link)
or loads a slot of its frame. A needed unit is elaborated whole, in its place among the units, and its frame
is a root of the collector; its routine is a needed routine itself, so what the elaboration of one unit reads
of another makes that one needed as well. Of another unit nothing is written and nothing is elaborated: its
frame is the head alone, for the static chain to pass through. What the elaboration of a unit does to anything
but its own frame is not asked for: a unit of the core is there for what it declares (today no unit of the
core does more: none writes to a file, the failures of the core go through the C runtime).

A wrong "not needed" cannot stay quiet. The text names the units it elaborates and why (`/* pa68 core:
elaborated: PLATFORM BIGNUM REALMATH REALMATHL NUMTEXT; not elaborated: STANDARD GA68 */`, then for each the
place that needs it), and the recipe of `rtcore.c` compares that line with `RT_CORE_UNITS` of the Makefile: a
core that comes to need the prelude (a routine that applies something of it: then every start pays for the
prelude twice) or loses a unit stops the build, with the place. A routine of the core that read a slot of a unit
left out, or named a routine left out, would not compile (the frame's layout and the routine are not in the
text). And the recipe of the runtime library compares what its C objects call of the core with what the core
exports: a helper of the ABI text that calls a routine the core does not hold stops the build, not the link of
the first program. The rule is tried on small cores of their own (`tests/core`, `tests/tools/core-check.py`:
units that are read, a unit that only the elaboration of another reads, a unit left out between two that are
needed, a module whose elaboration sets what its routine reads, a core that needs the prelude, one that exports
nothing, one that fails and names its place), which are compiled, read, linked beside the real core and
called, with the optimiser too. The stage-1 compilers write the bytes of stage 0's core. The native emitter
writes no core and keeps every routine under `--runtime`.

What a start takes now (the least of 2000 starts, before and now in turns):

| | before | now |
|---|---|---|
| a C program that does nothing | 0.21 ms, 58 page faults | |
| the runtime alone (an empty program in C) | 2.18 ms, 1375 | 0.68 ms, 651 |
| one line printed, natively | 2.50 ms, 1756 | 0.87 ms, 861 |
| one line printed, through C | 2.42 ms, 1692 | 0.87 ms, 870 |
| the same with the optimiser, natively and through C | 2.46 and 2.42 ms | 0.82 and 0.80 ms, 778 and 796 |
| a library module asked, natively | 2.51 ms, 1758 | 0.87 ms, 864 |
| the text of the core, `rtcore.c` | 92 390 lines | 43 020 |
| the C compiler on it | 9.3 s | 4.5 s |
| the runtime library; the executable of one line | 10.7 MB; 13.2 MB | 5.9 MB; 10.1 MB |
| the bootstrap stage from nothing (`make -j8 all`) | 48 s, 96 s of processor time | 44 s, 92 s |
| one line compiled natively; through C | 0.63 s; 1.57 s | 0.59 s; 1.41 s |

What was left of the core's start was nearly all one thing: the first unit that takes storage (REALMATH's
tables) paid for the collector's way of taking memory, which cleared a span of 256 KiB by hand for the first block
of every size (64 page faults each). X97 took that out ("Where the heap's memory comes from", below): a start
takes 0.39 to 0.44 ms and 94 to 155 page faults above the C program's now. The loader's part and the program's
own prelude are in the roadmap.

`make check-start` holds the slice's checks: the constants; the rule on the small cores and on the core
itself; the reader of the platform record against a model on generated systems (`tests/tools/platform-check.py`:
what machines report and what they might; the record read once a process; the record of the prelude on every
engine against the model's reading of this machine); and `tests/tools/startcost-check.py`, which starts a program
that does nothing, one that prints a line and one that asks a library module, natively and through C, 300
times each beside a C program that does nothing, and bounds the page faults of a start above the C program's
(220 since X97; they are 94 to 155, were 787 to 809 before X97, and over a thousand starts of one
executable they scatter by 7 to 10) and its least time as a multiple of the C program's (3.5 since X97; it is
2.0 to 2.3, 2.2 to 2.4 inside a whole check, was 3.7 to 3.9 before X97 and 11 to 12 before X96). The
build before X96 fails all twelve bounds, and so does the build before X97. The time bound has room on purpose
(time depends on what else the machine does): a loss of 0.1 ms without a page fault passes it, a loss of half
a millisecond does not.

## What a frame costs: the interpreter's `hole` (X101)

The reference interpreter is a PA/68 program, and the one that PA/68 builds (stage 1: what a self-hosted system
runs, and what `make check-fp-stage1` runs) pays for its frames as every program of PA/68 does: the native emitter
gives every declaration and every value of a routine a place of its own in the routine's frame, also where two of
them stand in alternatives of a choice that never live at once, and the prologue clears the frame at every entry.
The interpreter's routine `hole` (`src/engine/interp.a68`) is entered for every hole of the interpreted program,
which is every operator and every routine of the prelude that is an intrinsic. It was one case clause over the 180
groups of holes: a frame of 142 016 bytes, cleared by one string store at every entry, with 21 calls of the runtime
for the slots that hold rows. Counted in the native text (a counter behind the entry of every routine) on eight
interpreted programs of some seconds each, that one frame was 59 to 78 % of everything the prologues of a run
cleared wherever a program has operators, and timed (a copy of the native text in which that store is made twice)
the clearing was 0.3 to 1.0 s of the 2.6 to 4.4 s of a run, a twelfth to a quarter (two texts that differ by one
instruction also differ by up to a tenth on a program that enters `hole` 208 times, by where their code lies: the
table below is the measure).

So every alternative of `hole` is a routine of its own (`hole_int_plus`, `hole_string_plus`, ...: the name of the
first hole of its group), beside a table indexed by the group (`hole_op`, filled by assignment as `exec_op` is for
the instructions); `hole` keeps what is common: the hole's code, the arguments, the 128-bit sizes, the checks behind
the alternative. Its frame is 7920 bytes, a handler's a kilobyte at the median (the largest, that of the complex
assigning operators, 12 896); `run_program`, entered once a run, has the 180 routine values (48 656 bytes where it
had 35 648). The least user and system time of three fresh copies of each executable in two rounds (a copy of an
executable differs from another by some per cent by where its pages lie; at the bootstrap stage, where a run
scatters by a tenth, the median of nine rounds), one program at a time:

| interpreted program | natively: before | behind | through C: before | behind | bootstrap stage: before | behind |
|---|---|---|---|---|---|---|
| integer operators in a loop | 3.64 s | 2.53 s | 2.29 s | 1.89 s | 0.66 s | 0.61 s |
| real operators and functions | 3.74 s | 3.23 s | 3.48 s | 3.38 s | 0.78 s | 0.77 s |
| `LONG INT` and `LONG REAL` operators | 3.80 s | 3.46 s | 3.02 s | 2.94 s | 1.23 s | 1.24 s |
| strings and rows | 3.88 s | 2.84 s | 2.53 s | 2.52 s | 0.79 s | 0.76 s |
| `put`, `whole`, `fixed`, a format | 4.37 s | 3.49 s | 3.17 s | 3.04 s | 1.07 s | 1.04 s |
| a recursion (`fib (26)`) | 2.72 s | 1.99 s | 2.20 s | 1.84 s | 0.63 s | 0.64 s |
| a `DPAR FOR` over a row | 4.36 s | 3.90 s | 4.32 s | 4.12 s | 1.35 s | 1.33 s |
| calls of the program's own routines (the control) | 3.51 s | 3.49 s | 3.17 s | 3.14 s | 1.31 s | 1.26 s |

Through C the gain is smaller, because the frame was: there a frame holds a routine's declarations alone (the C
function clears that structure at its entry), and the values are locals of the C function, which the C compiler
places as it likes and does not clear. What the prologues of a run clear, natively:

| interpreted program | entries of `hole` | cleared by all prologues, before | of that by `hole`'s | cleared behind | of that by `hole`'s |
|---|---|---|---|---|---|
| integer operators in a loop | 1 800 208 | 326.7 GB | 78.3 % | 87.2 GB | 16.3 % |
| real operators and functions | 810 208 | 196.0 GB | 58.7 % | 88.2 GB | 7.3 % |
| `LONG INT` and `LONG REAL` operators | 480 208 | 103.2 GB | 66.1 % | 38.9 GB | 9.8 % |
| strings and rows | 1 518 951 | 302.5 GB | 71.3 % | 100.8 GB | 11.9 % |
| `put`, `whole`, `fixed`, a format | 1 166 736 | 252.8 GB | 65.5 % | 97.5 GB | 9.5 % |
| a recursion (`fib (26)`) | 982 294 | 180.3 GB | 77.4 % | 49.5 GB | 15.7 % |
| a `DPAR FOR` over a row | 840 220 | 188.6 GB | 63.3 % | 76.8 GB | 8.7 % |
| calls of the program's own routines (the control) | 208 | 118.9 GB | 0.0 % | 118.9 GB | 0.0 % |

The interpreter of the bootstrap stage (the one the checks run on) calls a handler through the row where it took an
alternative of the clause: its times are the last two columns, its start takes the page faults it took
(`tests/tools/toolcost-check.py`), and the run check of 892 programs on both builds in turns took: behind 12.4 s
(265 s of the processors), before 12.5 s (267 s of the processors), before 12.4 s (264 s of the processors), behind
12.5 s (265 s of the processors). The figures were measured with the emitter as it stood when X99 had landed, which
clears a frame whole (above 512 bytes by a string store); what the seconds owe to that would change with the
emitter's rule, the sizes of the frames and the entries would not.

`tests/tools/interpframes-check.py` (in `make check-fp-stage1`, which builds the interpreter) reads from the native
text that it stays so: `step` and `op_hole` at most 2048 bytes (they have 1424 and 1040), `hole` at most 10 240, a
handler at most 16 384, and every handler of the source there with a body; the interpreter before fails it. `make
check-dispatch` holds the table against the groups (a handler for every group, named after the group's first hole).
A new hole of the interpreter is a routine `hole_<name>` and a line of `hole_op` (or a variant of an existing
handler), never an alternative of a clause in `hole`.

That the interpreter is the same was judged by the bytes: the interpreters before and behind on every program of the
test directories, the session transcripts, the MC Test Set and generated programs (895 programs at the bootstrap
stage, 562 once more with the optimiser, 881 on the interpreter that PA/68 builds natively and 881 on the one
through C): what they print, what they say, their status and what they leave are the same (at stage 1, 5 programs
natively and 3 through C ended on one side only within the comparison's time or under its cap on memory, and are the
same when run again alone; 9 natively and ten through C end on neither side and say nothing: tests written for the
compiled engines, and the programs of the test set that its table has the reference engine skip). And by a defect
for each of the 180 alternatives (the handler left out: nothing done, an undefined value yielded) on the same
programs: 165 are told, 15 belong to holes that no test enters. Of those, eleven are names of the catalogue that no
unit of the standard environment has as the body of a routine, so that no program can reach them; four are of the
layer of GNU names: `string_to_int` and `string_to_real`, which the reference interpreter alone has, the one
alternative of `gets` and `getchar`, which no engine has, and `perror`, which every engine has alike and no test
asks yet (the roadmap); `tests/run/holes_reached.a68` and `holes_assert.a68` ask the sixteen alternatives that no
test had entered and the twenty-six that the prelude's own elaboration enters and no test had read.

## Where the heap's memory comes from (X97)

Until X97 the collector took every span of 256 KiB, and every large block below 4 MiB, from the C library by an
aligned `alloc_zeroed`, which writes every byte: 64 page faults for the first block of a size class, 259 for a row
of 1 MiB of which two elements are used, under the allocator's lock once there were workers. A span or a large block
that a collection found empty went back to the C library and was taken and written again for the next block, and
every block was cleared once more when it was handed out. A start paid for it first (650 to 700 of the 800 page
faults that X96 had left), a program of tasks most: 9.8 million page faults for 46 GB of rows at sixteen workers,
6.3 of its 7.0 seconds in the system.

Now the memory is the system's zero pages, and a page is left alone until a block on it is handed out
(`rt/sys/src/gc.rs`, whose head comment is the short form of this section):

- **Arenas.** Spans and large blocks below 4 MiB lie in arenas mapped from the system: 32 MiB the first, each later
  one twice the one before up to 1 GiB (addresses cost nothing; where the system refuses one, a smaller one is asked
  for). An arena asks the system for no huge pages, and is cut into granules of 256 KiB: a span is a granule, a
  large block a run of them. Nothing clears fresh memory by hand, and a span is carved as its blocks are asked for,
  not threaded onto a free list when it is made. (A block of 4 MiB or more is a mapping of its own, as since X14.)
- **Cleared where used.** A block is free and zero, in use, or free and used, and a span knows which of its granules
  had been used before it got them. A block is cleared when it is handed out only where it or its granule has been
  used, and only as far as it is asked for.
- **Touched where it will be read.** A page of zero from the system that is read before it is written costs two page
  faults (the system's zero page, then its own), where it costs one when it is written first, and in a program of
  several threads the second one interrupts the others. So a block that nobody has had is written to when it is
  handed out, a zero a page, as far as it was asked for, in two cases: it is of a size class (up to 32 KiB: a small
  block is used as it was asked for), or its layout holds pointers and a collection has run (the collector reads
  every word of such a block when it marks it, whatever the program does; a program that never collects, as one
  compiled through C, has no such reader). A large block of plain values is left as the system gave it: of a row of
  a megabyte of which two elements are used two pages exist.
- **Kept.** What a collection finds empty goes to the collector's own free runs (granules joined with their
  neighbours) and counts as used. A run is taken again by the best fit, by any class or by a large block, and a run
  with used granules before a run of zero pages: what is resident is taken first.
- **Given back.** Used granules that are kept free go back to the system (`madvise`: the pages go, the addresses
  stay), granule by granule, on two occasions. At the end of a collection: all that is more than twice of what the
  program is to take until the next collection (the allowance, or what it took before this collection where that was
  more: many workers allocate on while a collection is being called for), and half of what is idle, which is what
  nobody took in the time of the last eight collections; never less than 4 MiB at a time. And when the program takes
  zero pages (fresh memory, or a run given back before) while used granules lie free: these are then pieces that
  hold nothing of what is asked for, and as many bytes of them go back, 4 MiB at a time, so that what is resident
  does not grow by fresh memory beside memory that is kept to be taken.
- **Zero pages only where the system took them.** A granule that is given back counts as zero pages only where the
  system says that it has taken it. Where it does not (a page that foreign code has locked: the system takes what
  lies before it in the call and fails; a sandbox that refuses the call), every granule of the call is asked for by
  itself, and one that is not taken stays a used granule: it is cleared when it is handed out, and is not asked for
  again while it lies free.
- **Threads.** A thread's cache gets blocks that have been used as the first part of the class's free list, cut off
  as it is linked, and blocks that nobody has had as a range of addresses, the whole rest of a span. Nothing is
  written into those under the lock, a thread touches the pages of spans of its own, and it pays for its range 32
  KiB at a time without the lock (the heap's account is added to atomically once there are threads). What a
  collection finds unused of a range is the span's again, as if it had never been handed over. A large block is
  taken, cleared and touched under the lock.

### What it costs now

The least of three runs, the build before and this one in turns, under the lock that keeps other heavy runs away
(`plan/scratch/x97/bench/tables.py` and `plan/scratch/x97/r2/final3.sh`, `final4.sh`; the tables are
`build/validation/x97/tables/`, and its `README.txt` says which build each was made with; a machine of 64 cores and
128 threads; both builds of main's e1b6e75). Resident sets are the largest of a run.

| | before | now |
|---|---|---|
| a start: page faults above those of a C program that does nothing (58) | 787 to 809 | 94 to 155 |
| a start: least time (the C program: 0.18 ms) | 0.69 to 0.72 ms | 0.39 to 0.44 ms |
| the first block of 100 bytes after the collector's start; again after a collection | 76 page faults; 66 | 12; 3 |
| a row of 1 MiB taken: fresh; again after a collection | 139 µs, 269 page faults; 140 µs, 259 | 25 µs, 10; 14 µs, 0 |
| 4096 rows of 1 MiB, two elements used | 0.585 s, 1 062 000 page faults, 23 MiB resident | 0.044 s, 4818, 20 MiB |
| 256 rows of 1 MiB, every element written | 0.104 s, 67 000 | 0.071 s, 5071 |
| a list of a million cells built and dropped twelve times | 0.492 s, 147 000, 215 MiB | 0.408 s, 53 000, 204 MiB |
| a hundred thousand texts put together, ten times | 1.09 s, 313 000 | 0.926 s, 4914 |
| 256 tasks that make 2000 rows of 8 KiB and 200 of 800 KiB each: 1 worker | 1.71 s (1.02 s in the system, summed over the workers), 2 115 000 page faults, 34 MiB | 0.54 s (0.01 s), 6710, 27 MiB |
| 16 workers | 7.10 s (6.37 s), 9 696 000, 65 MiB | 1.23 s (0.65 s), 90 000, 52 MiB |
| 128 workers | 10.42 s (21.07 s), 9 058 000, 125 MiB | 3.60 s (10.65 s), 132 000, 105 MiB |
| 512 bodies that hold forty small rows each, 128 workers | 0.065 s, 18 000, 42 MiB | 0.029 s, 13 000, 11 MiB |
| 32 copies of the task program at once, four workers each | 29.4 s; 49 s user and 896 s system in all | 12.4 s; 422 s user and 12 s system in all |
| 32 copies of the texts program at once | 1.28 s; 28 s user and 10.5 s system in all | 0.95 s; 29 s and 0.2 s |
| the stage-1 compiler on its own text, one worker: natively; through C | 10.90 s, 2.44 GiB; 9.19 s, 1.32 GiB | 10.79 s, 2.26 GiB; 8.27 s, 1.21 GiB |
| the same at sixteen workers | 7.76 s, 2.70 GiB; 6.79 s, 1.41 GiB | 7.37 s, 2.47 GiB; 6.14 s, 1.22 GiB |

Rows of 4 MiB and more are as they were (mappings of their own): 0.28 and 1.21 s for 1 and 4 GiB of them written
before, 0.28 and 1.21 now. Small blocks that come and go: 11.7 ns a block for 14.5 at 32 bytes of which an eighth is
kept, 90 ns for 100 at 1000 bytes, 102 ns for 104 for blocks of mixed sizes. Copies of the task program side by side
at one worker each are the fifth place below. The benchmarks of X80 and X81 (rows of 64 MB, mapped by themselves)
were measured on the collector as first built and not again (nothing that changed since reaches a block mapped by
itself): the same within what nine runs in turns differ by, 2.1 to 2.4 ms a round at sixteen workers and 14 to 24 ms
at one, on both builds (`tables.r1/pairs.txt`).

### What was decided, and by which table

The collector as it was not built is `plan/scratch/x97/bench/variants.py` (exact edits each), measured beside the
one that was. Two collectors that run the same code on a program differed by up to a fifth in these tables: smaller
differences decide nothing.

The first five were decided before the review, on the collector as first built; what they decided has not changed
since, and their tables were not made again (`tables.r1/variants.txt`).

- **No huge pages in the arenas.** With them memory that grows comes faster: blocks of mixed sizes 93 ns a block for
  129, blocks of 16 KB of which an eighth is kept 588 ns for 760, sixteen threads that take 2.5 GB of fresh blocks
  0.044 s for 0.108. But a huge page is resident whole at its first touch: 128 workers that allocate a little each
  (the 512 bodies above) held 153 MB with them, 13 MB without, 47 MB before X97, and the task program at 128 workers
  196 MB for 126 (145 before). The contract is that a program holds no more than it did, so the arenas have the
  system's small pages, and say so to the system (`MADV_NOHUGEPAGE`: it holds also where a system gives huge pages
  to every mapping, and a granule that is given back is then given back: a part of a huge page would stay on the
  system's account, and the system may make a huge page of it again). Blocks mapped by themselves ask for huge pages
  as before.
- **Cleared at the handing out, not at the sweep.** The sweep runs while every worker waits, and it would clear
  whole blocks, also those that are never taken again: the collections of the task program took 471 ms for 25 at one
  worker and 1173 ms for 216 at sixteen, those of the texts 49 ms for 5, and at 128 workers the program held 365 MB
  for 126.
- **Kept, and what goes back at a collection.** Giving back at once all that the allowance does not cover is 1.26 s
  for 0.51 on the task program at one worker (1.9 million page faults for 6600) and 1.59 s for 1.23 at sixteen.
  Giving nothing back is as fast as the rule (0.48, 1.27 and 3.49 s at 1, 16 and 128 workers for 0.51, 1.23 and
  3.47) and keeps what a program has freed for good (`tests/native/fresh_test.c`: 266 MB resident where the rule
  leaves 36). The first rule tried, half of what nobody took since the last collection and all beyond twice the
  allowance, gave back and took again 1.9 GB at sixteen workers and 6.2 GB at 128 (0.5 and 1.3 GB by the rule
  above), and blocks of 16 KB of which none is kept cost 1729 ns for 824: many workers take far more than the
  allowance before a collection comes, and their need goes up and down between two collections. Hence "what it took
  before" and "eight collections".
- **A thread's range is the rest of a span, paid for without the lock.** Measured while it was built, not under the
  lock: with ranges of 32 KiB, 128 threads that take fresh blocks of 8 KB spent 106 s in the system; with whole
  rests paid for under the lock 58 s; as built 23 to 34 s.
- **A small routine hands a block out.** The first version was 1.5 to 2 ns a block slower than the build before on
  small blocks of which an eighth is kept (12.4 ns for 11.0 at 32 bytes, on one processor, eleven runs in turns).
  The routine that hands a block out is small and stands in its caller, a large block's case is a routine apart, and
  up to 64 bytes are cleared by words in place.

The others were decided after the first review of the slice (`build/validation/x97/review/report1.md`), which had
found a fresh page that is read first to cost more than was said, and free storage in pieces to stay resident; each
beside the collector as first built and beside the collectors that take the next step or leave one out
(`tables/decide_touch.txt`, `decide_touch_threads.txt`, `decide_pointers.txt`, `decide_pieces.txt`,
`tasks_memory.txt`; the collectors of the first, the third and the fourth table are all of the work commit before
the last, which made a large block ready outside the lock: what one thread runs is the final text in them, in
another layout of the build, and each table compares like with like).

- **What is touched when it is handed out: the blocks of the classes.** Blocks that are all kept, each read whole
  and then written whole, by the time of the build before: left as the system gave them, 1.08 to 1.29 in the seven
  classes that do not divide a page (a block's end lies on the page of the next block's header), 1.14 to 1.24 from 6
  to 32 KiB, and with two threads at work 1.20 to 1.31 (0.85 to 0.94 with four). Touched up to a page: 0.85 to 1.03
  below a page, and the larger classes as they were. Touched in every class: 0.86 to 1.00 up to 32 KiB (0.64 with
  two threads, 0.31 to 0.37 with four), and written first the same as untouched (0.74 to 0.92). The price is a block
  of which little is used: of 12 to 32 KiB with its first and its last byte written, 0.79 to 0.88 of before where it
  was 0.22 to 0.58 (three to eight page faults for two, and its pages resident as before X97); up to 8 KiB nothing
  is lost (a block of two pages has both touched by its two bytes). One step further, large blocks of plain values
  of one granule touched too: read first 0.85 to 0.87 from 40 to 128 KiB, for 1.16 to 1.30 untouched; with a byte or
  two written 0.79 to 0.83 for 0.04 to 0.15. There the slice's gain for rows that are hardly used would be gone (a
  buffer of 64 KiB, a row made large beforehand), so the line is at the classes: a block of a size class is used as
  it was asked for, a large block of plain values is left as the system gave it.
- **And the blocks that hold pointers, once a collection has run.** The collector reads every word of such a block
  when it marks it, so a large row of names that is made and filled later is read first by the collector. A program
  of 256 rows of 131 072 names, and of 1024 rows of 32 768, made first and filled afterwards (`names_later.a68` of
  the review): not touched 1.09 and 1.19 of before, touched 0.90 and 1.02; rows of words at the layer, with the
  collections the collector calls for: the collections take 23 ms in all where they took 28 to 29 (21 to 22 before;
  in the final build, whose marking routine is the same instructions at another place, 27 to 28: the first of the
  places below). Touched from the first block on, also before any collection: 0.97 and 1.08 in the program, and a
  program that never collects pays for nothing: through C, where nothing is collected and a row of integers is words
  to the collector, 256 rows of 1 MiB of which two elements are used take 47 ms and 258 MiB for 1.2 ms and 14 MiB.
  So a block that holds pointers is touched only once a collection has run; what that leaves is the rows a program
  makes before its first collection (the first 16 MiB it allocates), which are in the next part.
- **Free storage in pieces: used runs first, and zero pages answered.** The shapes are the review's: blocks of one
  size made and written, all but every second (or third, or fourth) dropped, and blocks of another size, which do
  not go where the dropped ones lay, made until the program holds as much as before, six times; the largest resident
  set by that of the build before. As first built: 1.18, 1.34, 1.39 and 1.43 in four of nine shapes (its rule keeps
  what the program is to take again, and the program takes fresh memory instead). Given back by granules and not by
  whole units of 2 MiB, and nothing else: the same four figures (the rule gives back what has lain for eight
  collections, and the largest resident set is reached before that), with two other shapes lower (0.75 for 0.86,
  0.90 for 0.98). With as many bytes of the used granules given back as the program takes of zero pages meanwhile:
  0.76, 0.81, 0.99 and 0.98, but in 0.90 to 1.05 of the time of before where the collector as first built took 0.57
  to 0.71 (a block that goes where zero pages fit exactly pays for its page faults, and a used run beside it is
  given back). With a run that has used granules taken before a run of zero pages as well: 0.84, 0.82, 1.01 and 1.00
  of the resident set in 0.49 to 0.67 of the time, and over all nine shapes at most 1.01 of the resident set and
  0.87 of the time of before (4 MiB are owed before any is given back). That is what was built.
- **A large block is made ready under the allocator's lock, as before.** It was tried outside it (the span taken
  under the lock, the clearing and touching done by the thread that asked, as for the blocks of a class). The
  program of tasks that make rows of 800 KB was then 1.8 times as fast at sixteen workers (0.77 to 0.80 s for 1.40
  to 1.43) and 2.2 times at 64 and at 128 (1.62 to 1.66 s for 3.57 to 3.72), and at 128 workers it held 345 to 358
  MiB where it holds 84 to 98 with the lock around it and held 112 to 121 before X97 (at 64 workers 134 to 166 MiB
  for 32 to 39, and 63 to 75 before): outside the lock the workers have their rows at once (85 to 98 MiB alive at a
  collection where the lock lets 17 to 24 be), and the allowance until the next collection goes by what is alive.
  The contract is that a program holds no more than it did, so the lock stays around a large block's clearing; the
  measurement is in the roadmap.

### Where it is not better, as measured

Each with its figures, its range, and what a program has to do to meet it. Nothing was designed around them beyond
what the decisions above say; where another way was measured, its table is given.

The figures are of the review's own harnesses, run again by the author on the final tree beside the build before
(`tables/review_*.txt`; `build/validation/x97/review/work` has the harnesses), and of `tables/notbetter.txt`,
`side.txt`, `tasks_memory.txt`. A figure like 1.24 is the new collector's time by that of the build before.

1. **A large row of plain values that is read before it is written.** A page of zero from the system that is read
   first costs two page faults, the system's zero page and then its own; before, the collector's clearing had
   written the page. Blocks of the size classes and blocks that hold pointers are touched when they are handed out,
   so this is left for large blocks of plain values (33 KB to 4 MiB) on memory nobody has had.
   - One thread, a block read whole and then written whole: 1.09 at 33 KB, 1.15 at 40 KB, 1.27 at 64 KiB, 1.31 to
     1.35 at 100 to 128 KiB, 1.42 to 1.52 from 256 KiB to 4 MiB less a page (513 page faults for 259 at 1 MiB); read
     byte by byte, a slower reader, 1.09 to 1.24. A program of 256 rows of 1 MiB that are all kept, each summed and
     then filled: 0.206 s for 0.188 (131 800 page faults for 67 400). Not met: blocks up to 32 KiB (0.86 to 0.97),
     blocks of 4 MiB and more (0.95), a block written first (0.76 to 1.00) or only read (0.48 to 1.02), a counter
     raised in every 64th byte by one instruction (0.80 to 1.05), a row taken again after a collection (0.12 to
     0.76).
   - Several threads, each reading its fresh blocks and then writing them (the review's `par.c`;
     `tables/review_threads.txt`): blocks of 40 KB to 1 MiB take 1.2 to 1.8 of the time of before with two threads,
     0.9 to 1.0 with four, 0.6 to 0.8 with eight, 0.5 to 0.7 with sixteen and 0.2 to 0.6 with 128 (the second page
     fault of a page takes its translation out of the other threads' processors: the system time summed over the
     threads is 2.5 to 3.9 times that of before with two and four threads, 5 to 13 times with eight and sixteen, 15
     to 30 times with 128). The table of an hour before, of the work commit before this one, had 1.7 to 2.3 with two
     threads, 1.4 to 1.6 with four and 0.7 to 1.2 with eight (`tables/of_cf2f25e/review_threads.txt`): that is the
     range. Blocks of 700 bytes and of 8 KB, which are touched, take 0.53 to 0.54 with two threads and 0.37 to 0.42
     with four (left as the system gave them: 1.20 to 1.31 and 0.85 to 0.94, `tables/decide_touch_threads.txt`).
     Written first, every size takes 0.45 to 0.54 with two threads and 0.10 to 0.36 with four and more. In a
     program, the bodies of a parallel loop that sum rows before they fill them (the review's `workers_read.a68`;
     `tables/review_programs_workers.txt`): rows of 1 MiB 1.10, 1.26, 1.08, 0.73 and 0.54 of before at two, four,
     eight, sixteen and 32 workers (1.44 at four in the table of an hour before), rows of 40 KB 1.04, 1.10, 0.94,
     0.73 and 0.55, rows of 3 KB, which are touched, 0.98, 0.80, 0.63, 0.44 and 0.34. With sixteen workers and rows
     of 1 MiB that program, reading or writing first, also holds 959 to 961 MiB for 899 to 903 (1.06; 0.82 to 0.99
     at every other number of workers and size of row in the table).
   - Rows that hold pointers. They are touched once a collection has run, so what is left is the rows made before
     the program's first collection (the first 16 MiB it allocates; before a collection has run, nothing says that a
     collector will read them). The review's harness that makes 256 MiB of rows of words before any collection and
     then collects once (`scan.c`) takes 1.16 and 1.06 of the time of before with rows of 1 MiB and of 256 KiB, the
     collection 37 to 38 ms for 28 (131 400 page faults for 66 300); with rows of 32 KiB and of 3000 bytes, which
     are touched, 0.88. Its program of rows of names that are made and filled later (`names_later.a68`) takes 0.94
     and 0.83 with 512 MiB of them, and 0.99 with 48 rows of 1 MiB, all made before the first collection (28 900
     page faults for 25 600).
   - The collections in one harness, not explained. 256 MiB of rows of words made first and filled later at the
     layer, with the three collections the collector calls for while they are made (`bench/gcbench.c names`): 0.95
     to 1.09 of the time of before in all, the collections 27 to 29 ms for 21 to 24 with rows of 32 KiB to 1 MiB (39
     to 40 for 35 to 36 with rows of 3000 bytes). The collector of the work commit before this one takes 22 to 23 ms
     there. It differs in one hunk that one thread never runs; the routine that marks and sweeps is the same
     instruction for instruction and stands 240 bytes further on in the executable; both mark the same blocks at the
     same three moments and take the same page faults. The review's harness and program above do not show the
     difference (37.0 and 38.5 ms, 28.8 and 29.4 ms for the two). Where it comes from was not found; the same
     variation shows between the collectors of the decisions' tables, by 4 to 5 ms (`tables/names_builds.txt`,
     `decide_pointers.txt`).
   What a program has to do to meet it: make rows of plain values of more than 32 KiB while its heap grows (no
   collection has freed storage that fits), and read their elements before it writes them: a table that is summed or
   searched before it is filled, or counted up element by element (`a[i] +:= x` is a load and a store). It loses
   most where two to eight workers do so at once. The makers of rows write first where an element has a value of its
   own (a blank, the bounds of a row) and leave the zeros, so the usual program writes first.
2. **Many threads that touch fresh memory at once wait for each other in the system**, where the allocator's lock
   used to make them take turns. Threads that take 20 000 fresh blocks of 8 KB each at once and write a byte a page,
   nothing collected; with two, four, eight, sixteen, 32, 64 and 128 threads the time is 0.60, 0.50, 0.37, 0.25,
   0.18, 0.12 and 0.11 of what it was, and the system time summed over the threads 1.2, 2.0, 2.9, 4.0, 5.3, 6.7 and
   11 times as much (38 s for 3.4 at 128 threads, in 0.43 s for 3.79). What a program has to do to meet it: let many
   workers make rows at the same time while the heap grows, the first parallel loop of a program that allocates in
   its bodies, or a heap that keeps growing. Once the heap has its size the workers take blocks that have been used,
   and no page fault is left: the task program spends 0.01 s of its 0.54 in the system at one worker (1.02 of 1.71
   before), 0.65 s summed over the workers at sixteen (6.4 before) and 10.7 s at 128 (21.1 before). The system
   alone, threads that write a byte a page of fresh memory (`tables.r1/touch.txt`, and `bench/touch2.c` for one
   mapping): 128 threads take 12 s of system time in mappings of their own and 13 to 27 s in one mapping, whatever
   the size of the pieces they take turns with.
3. **A granule counts as used as a whole.** A block that lies where a span or a large block was given up is cleared
   as far as it is asked for, whatever little of the granule had been touched. This is no loss against before (every
   span was written whole when it was taken), it is where the new collector does not gain. Rows of 1 MB of which a
   byte is written take 1.2 page faults each on memory nobody has had (247 before), and 244 where rows of 1 MB with
   a byte written had been given up (247 before), with 59 MiB resident for 11; such a row taken again and again is
   cleared in 14 µs each time (140 µs before, with its 259 page faults). What a program has to do to meet it: free
   rows of which it had used little, and then make rows of another size on their storage of which it again uses
   little.
4. **A block of 12 to 32 KiB of which little is used** has all its pages as before X97, not the one or two it uses:
   the price of touching the blocks of the classes. With its first and its last byte written such a block takes 0.79
   to 0.88 of before (three to eight page faults; two page faults and 0.22 to 0.58 if it were left as the system
   gave it), 2000 blocks of 24 KB with a byte written leave 48 MiB resident for 53 (10 MiB if they were left). What
   a program has to do to meet it: take blocks of 12 to 32 KiB and use a small part of each.
5. **Rows that are taken again are cleared by hand, and as many programs as the machine has threads meet its memory
   there.** Copies of the task program side by side, one worker each: one copy takes 0.49 s for 1.72, 32 copies 12.3
   s for 14.8, 64 copies 31.4 s for 31.2, and 128 copies 74.7 s for 65.7 (1.14 of before), their user time 8070 s in
   all for 1940 and their system time 12 s for 5440 (`tables/side.txt`). The rows that a copy takes between two
   collections (17 MB) do not stay in the caches that the copies share, so every clearing reads the row's old
   contents from the machine's memory and writes zeros back; before, such rows were mapped anew and the system
   cleared their pages. What a program has to do to meet it: run as many copies as the machine has threads, each
   taking and dropping rows of which it uses little, more of them between two collections than its share of the
   caches holds. Two other ways were measured on the collector as first built, each one exact edit (`variants.py`;
   `tables.r1/side3.txt`): giving everything back, so that the system clears what is touched again, took 50 s at 128
   copies for 75, and 1.42 s alone for 0.74; clearing a large block by stores that go past the caches took 45 s at
   128 copies for 75, 0.81 s alone for 0.74, and 41 µs for 8 for a row of 800 KB that is taken again at once. Each
   pays where the machine is full and costs where it is not; which blocks are cold is what a design would have to
   know, and that is in the roadmap.
6. **Free storage in pieces: the price of giving it back.** Where a program frees blocks between blocks that stay
   and then asks for blocks that do not go where they lay, the used pieces go back to the system as the program
   takes fresh memory, and are zero pages when something is put there later. In the nine shapes of the review the
   largest resident set is 0.69 to 1.01 of before (1.01: 553 MiB for 549, the 4 MiB that are owed before any is
   given back) and the time 0.47 to 0.89; in three of them the collector as first built, which kept the pieces, was
   faster (0.49, 0.65 and 0.69 of before for 0.74, 0.74 and 0.73). The review's program of such rows under the
   collector's own schedule: the largest resident set is 1.02 and 1.05 of before in two shapes of five (1508 MiB for
   1476, 1428 for 1365) and 0.82 to 1.00 in the three others, in 0.85 to 0.95 of the time; with collections twice as
   often (`PA68_GC=growth=1`) 1.00 in both shapes tried; with a collection at every allocation (the stress mode):
   the resident set is 0.75 to 0.94 of before, and the time 0.90 to 1.14 (1.14, 1.03 and 1.02 in three shapes of
   four: the giving back, and the page faults of what is taken again). What a program has to do to meet it: keep
   every second block of many and replace the others by blocks a little larger, again and again.
7. **Under a limit on addresses or on data** (`ulimit -v`, `ulimit -d`) a program of blocks of mixed sizes is
   refused earlier than before: it holds 141 blocks for 268 at a limit of 128 MiB, 812 for 903 at 512 MiB, 1861 for
   1995 at 1 GiB and 4024 for 4096 at 2 GiB, by either limit; of one size it holds as many or more (blocks of 48
   bytes twice as many, rows of 1 MiB 95 to 97 for 98 to 101 at 128 MiB and the same from 512 MiB on). An arena
   reserves its addresses ahead (32 MiB, then twice as much each time; a smaller one where the system refuses), and
   a block of 4 MiB or more is a mapping of its own, which cannot lie in what an arena has reserved. Every refusal
   is the failure `F-resource-exhaustion`, status 71, as before (`tables/review_limits.txt`; the review ran 990 such
   runs). The repairs of the review did not move it. What a program has to do to meet it: run under such a limit,
   near it, with large and small blocks.

### The contract, and what checks it

Every byte of a new block, as far as it was asked for, is zero when the block is handed out, whichever way its
memory came; the runtime leans on it wherever it makes a value (`pa_init_d` and `pa_n_init_at` write only what is
not zero: blanks, the bounds of rows; a task's record, a frame on the heap, a row's elements are taken as they
come). The bytes between what was asked for and a block's capacity are not promised and never were.

- `tests/native/fresh_test.c` (`make check-native`: as it is, `fresh_test rule`, `fresh_test pieces`, and the first
  and the third with `PA68_GC=poison`) asks the system layer alone. The page faults of memory that nobody touches
  (400 large blocks of 40 000 bytes with a byte written: 423; the first block of 22 classes: 54; eight rows of 1 MiB
  with two bytes written: 17; eight rows of 1 MiB of words before any collection: 16; a collection over 22 spans
  with a block in use each: none) and of memory that is touched at the handing out (4000 blocks of 3000 bytes read
  and then written: 3023, their pages, where the collector as first built took 5001; 300 blocks of 32 KiB: 2404 for
  4504; eight rows of 1 MiB of words made, marked by a collection and then written: 2066 for 4114); the mappings'
  own word for what they ask of the system (no huge pages for an arena, huge ones for a block mapped by itself). A
  model in one thread and in eight: blocks of every class, at the classes' edges, large ones and ones mapped by
  themselves, taken, checked for zero, filled to their capacity with a pattern of no zero byte, dropped at random
  and collected while the heap goes from 200 MiB to nearly nothing and back, so that spans are given up, taken by
  other classes and by large blocks, given back to the system and taken again; after every collection the blocks in
  use are compared with their patterns, what was dropped is free, words that point where a block was freed long ago
  are among the roots, and the heap's account is exactly what the model holds (before a collection: what it held,
  what it took, and no more than the caches may have paid in advance). What the system does not take: the test has
  the `madvise` that the collector calls and refuses every call (as a sandbox does), then lets the system refuse by
  itself (a page locked in each of six rows; played by that `madvise` where a system allows no lock): nothing counts
  as given back that was refused, a refused granule is not asked for again while it lies free, around a locked page
  everything but its granule goes, and every row handed out where the rows lay is zero. The rule of giving back, 24
  steps against the rule written a second time in the test, and free storage in pieces, 18 steps against the same
  second rule (a used run before a run of zero pages that fits better; fresh memory and zero pages beside used
  granules answered 4 MiB at a time; runs of single granules given back, rounded up to a granule).
- `PA68_GC=poison` makes a collection fill what it frees and what it gives back (before it asks the system), and
  compare its account of the free memory with the span map (a build with `PA68_GC_POISON` in its environment does so
  always; the unit test asks that the mode fills, both ways). The stress runs of the check have it on
  (`PA68_GC=stress,poison` in `check-gc`, `check-workers` and the rows of `check-limits`): a block handed out again
  without being cleared, and storage taken for given back that the system did not take, is a wrong result or a fault
  in a run. `tests/gc/reused.a68` is the program for the storage that changes hands (rows of six sizes, small and
  large, each lying where a row of another size lay, read before they are written), and `tests/gc/locked.a68` the
  one for what the system does not take (a C function locks a page in six rows of forty-eight; the rows made where
  they lay are read whole).
- `tests/tools/heapcost-check.py` (`make check-gc`) bounds the page faults and the largest resident set of five
  programs: rows of 1 MiB of which two elements are used, natively (4800 page faults; 531 000 before) and through C,
  where nothing is collected (10 MB resident; 271 MB before); tasks that make rows at four workers (8000 to 19 000;
  2.4 million before); 512 bodies at 128 workers (11 to 17 MB; 40 to 53 MB before, 153 MB with huge pages in the
  arenas); rows of names made first and filled later (29 100 page faults; 37 800 left as the system gave them, 25
  800 before); and the largest resident set of six shapes of free storage in pieces (`tests/native/pieces.c`, linked
  with the system layer: the collector as first built is beyond all six bounds, the build before X97 beyond four).
  `tests/tools/startcost-check.py` bounds a start at 220 page faults above a C program's and at 3.5 times its least
  time; the build before fails all twelve bounds.
- `plan/scratch/x97/defects_x97.py` plants 79 defects in copies of the system layer, each run against these checks:
  76 are caught (75 by the unit test, 33 by a run), every "not cleared when taken again" and every "taken for zero
  pages where the system did not take it" among them by a run under the stress mode (`tests/gc/reused.a68`,
  `tests/gc/locked.a68`) as well as by the unit test; the three that are not are named with their reasons (an
  addition to the heap's account lost between two threads now and then; a stale word that marks a block that is
  free; a fresh block of a class cleared where it is only to be touched, which writes the same pages).

The report of `PA68_GC=verbose` says at its end how many KiB of arenas are mapped, how many are kept free, and how
many were given back to the system in all. Of the programs of the bootstrap stage only `pa68i` holds this collector
(for the programs it runs); the others take their storage from the bootstrap compiler's library.

## Names in the emitted texts, and what writing them cost (X79)

The emitters write names into a program's text: of its files (for the positions of failures and for the
debugger), of its modes (in their descriptors). Between the quotes of a string a quote and a backslash are
escaped and a newline is written by its escape, in the assembler text (`quoted`) as in the C text (`q`); in a
comment a newline becomes a blank, and in a comment of the C text the mark that ends a comment is broken up. Until
X79 `quoted` did not quote (its backslash was a string of two characters, which no character equals) and the C
emitter put names between quotes as they were: a program in a file with a quote in its name was neither an
assembler text nor a C text. `tests/tools/names-check.py` (in `make check-native-run`) runs a program whose file has
a quote, a backslash, a blank and a newline in its name, in a directory called `starred*`, on every engine.

It was found by asking where the compiler built by the bootstrap compiler gets its storage (that compiler's
runtime gives nothing back; the calls of `malloc` were counted by their callers): a third of what `pa68c --native` asked
for on a program of one line went into `quoted`, which put the name of every mode together a character at a
time, a new string each; a tenth into the symbols of the program, copied whole for every mode that was spelled
(a row given as a value is a copy there). Written once into a row of its length, and spelled through a name:

| the compiler built by the bootstrap compiler | before | now |
|---|---|---|
| the native text of a program of one line | 0.81 s, 1.84 GB | 0.50 s, 1.03 GB |
| the native text of the compiler itself | 12.8 s, 33.7 GiB | 7.7 s, 18.0 GiB |
| the C text of the compiler itself | 4.5 s, 8.4 GiB | 4.3 s, 8.0 GiB |

The texts are the same, byte for byte. `tests/tools/needs-check.py --ratio 1.5` bounds what the compiler holds for
the native text of a program of one line by what it holds for the C text (1.4 times; it was 2.4).

## The upper halves of the vector registers (X87)

The text the emitter writes for reals is legacy SSE (`movsd`, `addsd`, `sqrtsd`). Such an instruction writes the
lower half of a vector register and keeps the upper one, and where the processor does not know the upper half to
be clear the instruction waits for the register's old value. A C compiler whose default is AVX (`-march=x86-64-v3`
on some systems; the one this was found on does not clear the registers by default either) copies and clears
structures through the wide registers and leaves their upper halves in use when the function returns. The runtime
was compiled so: the pool's `run_task` saves and restores a task's jump buffer through `%ymm0`, and of the
functions of `libpa68rt.a` 289 used a wide register and none cleared it. Behind the end of the first task
every real operation of the program waited, and a floating-point loop ran by the latencies of its instructions:
a routine with a loop over `sqrt`, called 400 000 times, took 0.32 s at the outer level and 1.45 s
inside the units of `DPAR`s nested five deep, and at 16 workers the same factor was missing from the gain. The
upper halves stay in use until something clears them, and the system does when it takes the processor away: the
same program took 1.56 s alone on a processor and 0.38 s where it shared one with a program that only spins
(`taskset`, user time). So the quiet machine paid most, and two tables of an evening disagreed.

The Makefile compiles the runtime's objects with `-mvzeroupper` where the C compiler has the option
(`PA68_RT_CFLAGS`; `CLEAR_UPPER` asks the compiler): a function that has used a wide register clears the upper
halves before it returns or calls. The objects are made again when the compiler or these flags change (X88:
`$(RT)/flags` holds what they were made with and is a prerequisite of theirs; a build directory of before the
option had kept its objects, and the check below said so). The programs of the C path keep `PA68_CFLAGS`, since
their text is the C compiler's own from end to end. `tests/tools/upper-check.py` (in `make check-native`) reads the objects, the system
layer's too: every function that names a `ymm` or `zmm` register has a `vzeroupper`; it first tries its rule on
a function compiled both ways and on an archive of the two. No output of a program shows the difference.

| | before | X87 |
|---|---|---|
| the routine called 400 000 times inside `DPAR`s nested five deep, one worker | 1.45 s | 0.32 s |
| the same, 16 workers | 0.14 s | 0.03 s |
| `DPAR FOR i TO n DO a[i] * 2.0 + 1.0 OD` over 8 million reals, one worker | 4.1 ns an element | 2.6 ns |
| the same, a round at 16 workers | 3.0 ms | 2.2 ms |
| the body calls a routine named outside, one worker | 8.1 ns | 4.8 ns |
| the same, a round at 16 workers | 5.5 ms | 3.5 ms |
| `map_real (a, f)` of the library, one worker | 8.1 ns | 5.0 ns |

A loop outside every task (the loop that sums, 2.6 ns an element), the tree of the library's sum and a
program that writes 300 000 reals take what they took, natively and through C. What is left: a C function of the
program's own (`NEST C`) may leave the upper halves in use in the same way, and the native text behind the call
then waits until a function of the runtime clears them (not measured). The emitter could clear them behind a
foreign call where the processor is known to have the wide registers (`Cpu`), or write real arithmetic in the VEX
forms, which keep no upper half.

## Position-independent mode (the JIT's objects, X6b)

`generate_native_pic` (module `NATIVE`) emits an *attempt* of a session (`doc/repl.md`): the routines of the units from
`first_unit` on, under the attempt's symbol prefix (`pa_a<k>_` instead of `pa_`), position independent. The whole-program
text is unchanged: the prefix `pa_`, local-exec thread-local accesses, `pa_native_entry`, the exported tables.

- Exported symbols are the routines (`<prefix>r<N>_<tag>`) and the frames of modules (`<prefix>g<N>`, `.globl` in this
  mode); thunks, frame maps, descriptors, constants and the position table are local to the object (no `.globl`).
  Routine numbers are prefix-stable across a session (the lowering numbers unit by unit) and frame layouts are recomputed
  identically from the unchanged IR of the earlier units, so an earlier attempt's declarations are addressed by its prefix
  and the same numbers; the driver passes the prefix of every earlier unit (`unit_prefix`).
- Calls need no change (the assembler emits `R_X86_64_PLT32` for `call sym`). The *address* of another attempt's routine or
  frame and of the runtime's variables (`pa_file_*`, `pa_gc_pending`, `pa_posix_errno`, `pa_column`) goes through the GOT
  (`movq sym@GOTPCREL(%rip), reg`: `lea_routine`, `lea_frame`, `lea_runtime`); own symbols stay PC-relative, the object is
  linked `-Bsymbolic`. Thread-local state uses the initial-exec model: `tls_addr (name, scratch)` emits
  `movq name@gottpoff(%rip), scratch` and yields `%fs:(scratch)`; each site names a register that is free there (`r11` in
  prologues and epilogue chains, `rcx` where `r11` is busy).
- The entry `<prefix>entry` registers the object's globals table, position table and unit names with the runtime
  (`pa_x_register_unit`, `rt/c/pa68native.c`: the collector scans every registered table, `pa_x_pos` searches the newest
  first) and runs the attempt's modules in order, each linked to the previous module's frame (a GOT load for a frame of
  an earlier attempt), then the program unit. The host (`rt/c/pa68jit.c`) builds and loads the object and runs the entry
  under `pa_stop_jb`; in a session a failure of the main thread sets the status and unwinds there instead of exiting.
