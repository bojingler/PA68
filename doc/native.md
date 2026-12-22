# The native backend (engine E3)

The native backend turns the typed IR (`doc/ir.md`) into x86-64 System V assembly, bit compatible
with the C backend's representation (`doc/cabi.md`): values, frames, environ ages and the runtime are
shared, so E3 code links with the runtime core and E2 versus E3 differential runs compare programs.
This document records what is implemented; the plan is `plan/e3_design.md`. Milestone C of the
Foundation (§11.3), the stage ladder on E3 with the precise collector scanning its frames, was reached on 2026-11-07.

## How this document is arranged

The sections were written as the slices landed; they are arranged here by what they are about, each with a
lead of a few lines. The long accounts (how a rule was found, the tables that decided it) follow the lead.

1. [How the backend is built and checked](#part-1-how-the-backend-is-built-and-checked)
   - [Slice S1: the runtime for a backend without a C compiler](#slice-s1-the-runtime-for-a-backend-without-a-c-compiler)
   - [Slices S2 to S4: the emitter, the drivers, the corpora](#slices-s2-to-s4-the-emitter-the-drivers-the-corpora)
   - [Slice S6: the native stage ladder](#slice-s6-the-native-stage-ladder)
   - [The differential beyond the goldens](#the-differential-beyond-the-goldens)
   - [Targets](#targets)
   - [Slice S5: debugging information](#slice-s5-debugging-information)
   - [Names in the emitted texts, and what writing them cost (X79)](#names-in-the-emitted-texts-and-what-writing-them-cost-x79)
   - [Frames by name (M3b)](#frames-by-name-m3b)
   - [Objects of modules compiled for linking (M3)](#objects-of-modules-compiled-for-linking-m3)
   - [Position-independent mode (the JIT's objects, X6b)](#position-independent-mode-the-jits-objects-x6b)
2. [Frames, starts and what a call costs](#part-2-frames-starts-and-what-a-call-costs)
   - [The routines a program needs (X78)](#the-routines-a-program-needs-x78)
   - [What a start costs (X96)](#what-a-start-costs-x96)
   - [What a prologue clears (X95)](#what-a-prologue-clears-x95)
   - [One place for what is never needed at once (X129)](#one-place-for-what-is-never-needed-at-once-x129)
   - [The scope of a united value (X112)](#the-scope-of-a-united-value-x112)
3. [Storage: the collector and the heap](#part-3-storage-the-collector-and-the-heap)
   - [The collector (G)](#the-collector-g)
   - [Where the heap's memory comes from (X97)](#where-the-heaps-memory-comes-from-x97)
   - [The collector's domains (X172a)](#the-collectors-domains-x172a)
   - [Vector generators and the table of sites (X172b)](#vector-generators-and-the-table-of-sites-x172b)
4. [The processor: its level, its vector units, the optimiser](#part-4-the-processor-its-level-its-vector-units-the-optimiser)
   - [WP X: the optimiser and the native code (slices X1 to X3)](#wp-x-the-optimiser-and-the-native-code-slices-x1-to-x3)
   - [The processor level of a build (X170b, D105)](#the-processor-level-of-a-build-x170b-d105)
   - [The C at -O2, and the blanks of a new row (X170d)](#the-c-at--o2-and-the-blanks-of-a-new-row-x170d)
   - [The upper halves of the vector registers (X87)](#the-upper-halves-of-the-vector-registers-x87)
   - [Packed loops: maps (X171)](#packed-loops-maps-x171)
   - [REAL homes (X171c)](#real-homes-x171c)
   - [`ENTIER` and `ROUND` in place, and a routine's cold part (X187)](#entier-and-round-in-place-and-a-routines-cold-part-x187)
5. [The reference interpreter as a native program](#part-5-the-reference-interpreter-as-a-native-program)
   - [What a frame costs: the interpreter's `hole` (X101)](#what-a-frame-costs-the-interpreters-hole-x101)
   - [What an instruction asks of the reference interpreter: denotations and modes (X104)](#what-an-instruction-asks-of-the-reference-interpreter-denotations-and-modes-x104)
   - [What a value of the reference interpreter is (X105)](#what-a-value-of-the-reference-interpreter-is-x105)
   - [What step and hole do rarely (X106)](#what-step-and-hole-do-rarely-x106)
   - [What the interpreter an installation ships pays (X179)](#what-the-interpreter-an-installation-ships-pays-x179)


## Part 1: How the backend is built and checked

### Slice S1: the runtime for a backend without a C compiler

**In short.** The native code calls the runtime's helpers by symbol: `rt/c/pa68entry.c` exports every inline helper of
`rt/c/pa68rt.h` as a linkable `pa_x_<name>`, so the C backend keeps its inlining and the native backend links against
`libpa68rt.a`.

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
environ age; `FLEX`), the union's payload offset, the row's element descriptor, the descriptor of the deflexed mode
where that is another (a flexible row, a row or a structure with one inside: RR 4.7.1, X128), a structure's or
union's component descriptors and the structure's field offsets, and the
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

### Slices S2 to S4: the emitter, the drivers, the corpora

**In short.** The emitter is the module `AMDSYSV` (`src/backend/amdsysv.a68`); `pa68c --native` writes GNU assembly
for x86-64 System V, `pa68nc` assembles and links it, `pa68nrun` runs it. Values, frames and environ ages are those of
the C backend, so the two engines' outputs can be compared program by program.

**The emitter** is the module `AMDSYSV` (`src/backend/amdsysv.a68`, `generate_amd64_sysv`; `NATIVE` selects it for the target, see Targets below), selected by
`pa68c --native`; `pa68nc` assembles and links (`cc`, `rt/c/pa68main.o`, `libpa68rt.a`, `libpa68sys.a`, and last
the start check `pa68start.o`, X170b),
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

**Operations.** Generators call `pa_n_init_storage` with the bound slots in an array on the machine stack and with
their node (a row that cannot be had is refused there before any storage is taken, X86: `doc/cabi.md`, "Storage"; the
count of a `DPAR FOR` comes from `pa_x_loop_count`, a text `n` times asks `pa_n_times_room` first, a number laid out
in a width `pa_x_width_room`); the upper bound of a trim is worked out in line (`subq`, `addq`, a `jo` behind each)
and, where a step leaves the integers, exactly by `pa_x_trim_up` behind the slice (the difference of a trim without
elements may be beyond the integers while the bound is not); the number of elements of a dimension is none where the
upper bound is less than the lower one, decided by the flags of the subtraction (`leaq 1(%rax), %rax` keeps them),
never by the sign of `u - l + 1`, which is the sign of nothing where the difference wrapped; slices check through
`pa_x_check_index`/`pa_x_check_trim` and build trim descriptors in the slot or on the heap; multi-dimensional displays
linearise their rows with `pa_x_linearize`; rowing, straightening (`pa_straighten_count_d`/`fill_d`), splicing, the
fields of a row of structures (`pa_n_select_row`), unions (tag chains leave at the first match), PAR as inline tasks
around `pa_x_task_push`/`pop`.

- The deterministic constructs go to the runtime's pool (`rt/c/pa68par.c`, `doc/cabi.md`): a DPAR unit, a DPAR FOR
  body and an ASYNC clause each get a heap record of their captured values and a thunk routine `pa_thI (pa_task *)`
  that copies the record into its frame, calls the body with the task's environ (the control value `56(%rbx)` first
  for a DPAR FOR body) and stores the value where the task says (a fresh heap cell for a future); the units are
  `pa_x_spawn`ed into the group of their DPAR (its pointer in the scratch area at 96) and joined at the `dpar`
  instruction, a `DPAR FOR` fills a `pa_dpar_for_args` record in the scratch area and calls `pa_x_dpar_for`, ASYNC
  calls `pa_n_new_fut`, AWAIT `pa_await_value` (the place of the value; `pa_x_await_run` where it has none).
- The thread-local runtime state (`pa_gc_frame_top`, `pa_ds_top`, `pa_env_counter`, `pa_task_path_len`) is addressed
  as `%fs:name@tpoff`.

**Holes.** Integral arithmetic through the overflow-aware entry points (`pa_x_add` …, the `pa_x_w…`
forms for 128 bits, results narrower than 64 bits fitted by `pa_x_fit_i`), reals in SSE with the FP8 and
FP4 formats rounded by `pa_x_round_fmt` after every operation and for every constant, `LONG REAL` on the
x87 stack (`fsubrp`, `fdivrp`: AT&T's operand order), complex numbers of every size (SSE for `SHORT`
and binary64 parts, x87 for `LONG`), strings through the runtime core (`pa68rt_stringplus`, …),
enquiries as constants, the system layer through `pa_x_h_…` whose integers are `pa_int` (a 128-bit
operand passes its low limb, a 128-bit result is sign extended). A hole without a native form fails
when elaborated, as under E2.

**The check set** (`--check=…`) reaches the shared runtime through `pa_native_checks` (bit 1 bounds,
bit 2 overflow, bit 4 the real check), a data symbol the program defines and that `pa68entry.c` and
`pa68desc.c` consult in place of the compile-time `PA_CHECK_…` of a C unit (a weak default serves
E2's programs). In a compiled session (X183) an operation takes the checks of the unit its text stands
in, which the code of every input keeps as it was compiled: the emitter is given the checks of every
unit and decides an operation's inline checks by its node (a plain bound of a mode an earlier input
declared is lowered where a later input applies the mode, with the declaration's nodes), and a helper of
the runtime asks the checks of the node it is given (`pa_checks_of`, the hook `pa_x_checks_at` that the
session's host sets), which every attempt's object noted when it registered its unit (a byte a node: the
newest attempt whose first node is not above it); a helper given no node (the vector kernels' offers) is
answered every check, so that a kernel declines whatever a check may decide and the library's loop
decides by its own checks. Without the hook a helper reads `pa_native_checks`.
`rt/c/pa68main.c` is the program unit of every native program: the shared state
(`PA_PROGRAM`), `pa_pos` from the emitted position table (`pa_npos`, `pa_unit_name`) and `main`,
which calls the emitted `pa_native_entry` (the modules, then the program) under `pa_stop_jb`.

**Native-only helpers** (`rt/c/pa68native.c`, prefix `pa_n_`): forms the C backend writes inline —
character rows, row allocation into a slot, the row of booleans of a word, packing, complex powers,
generator storage, the fields of a row of structures, 128-bit conversions and bit masks.

**Status.** The own tests and the corpora (`tests/run`, `tests/transput`, the ga68 testsuite and
MCTS: 649 programs) run natively through `pa68nrun` with the same goldens as E2 and no unexpected
failure (`make check-native-run` for the own tests, part of `check`; `make check-native-corpus` for all
of them). 

### Slice S6: the native stage ladder

**In short.** Stage 1 is built by the native backend (`make stage1`), and `make check-fixpoint` holds its outputs to
stage 0's for every source of the toolchain.

`make stage1` compiles the stage-1 programs (`pa68c`, `pa68run`, `pa68lex`, `pa68ir`) with the
native backend into `build/stage1` (the default ladder since D50; `stage1-c` is the C path); `make check-fixpoint` compares, for every source of
the toolchain, the C the natively built compiler emits and the IR dump of the natively built `pa68ir`
with stage 0's (`tests/tools/fixpoint-check.py`, the same tool as `check-fixpoint-c`). The natively
built tools reproduce stage 0 (see the journal of 2026-11-06 for the run). Small structures of 3, 5,
6 or 7 bytes (and 9 to 15) travel in integer registers as the ABI prescribes: the emitter loads them
with an over-read and stores exactly their bytes through a temporary, which the compiler's own
sources exercised first. The native tools run unoptimised memory-to-memory code: a few times slower
than the stage-0 tools (`ga68 -O1`), see the journal.

### The differential beyond the goldens

**In short.** `make check-diff-native` runs every program under the C and the native engine with the same options and
compares status, output and error stream.

The corpora carry no expected outputs: the goldens of `check-c` and `check-native-corpus` fix the exit
status and an empty standard error, and the own tests their standard output. `make check-diff-native`
runs every program (own tests and both corpora, minus the allow lists) under `pa68crun` and `pa68nrun`
with the same options and compares the exit status, the standard output and the standard error (file
names reduced to basenames), once as the harness runs them and once more with `--check=overflow`
(`tests/tools/diff-check.py`, spec 10.7). `make check-diff-engines` puts the reference interpreter
first and compares all three engines. The first runs (2026-11-07, 546 programs) found no difference
between the engines except `argv (1)`, which names the executable (`tests/c/diff-allow.txt`).

### Targets

**In short.** Everything of one platform is chosen through a target description (`src/backend/targets.a68`, D36): its
GNU triple, the emitter that serves it and the constants the emitter needs.

Platform specific parts carry the name of what they implement and are selected through a target description (decision
D36).

- `src/backend/targets.a68` (module `TARGETS`; the type `Target` folds to the same bold word, so the module is the
  plural) describes a target by its GNU triple, the emitter that serves it and the constants the emitter needs
  (pointer size, the C library's `jmp_buf` size laid into frames, the section of relocated pointer tables, the
  `setjmp` symbol, the stack note).
- Emitter modules are named by instruction set and calling convention: `AMDSYSV` (`src/backend/amdsysv.a68`,
  `generate_amd64_sysv`) is x86-64 System V for the GNU assembler on ELF; bold words carry no digits under ga68, so
  AMD64 is spelled `AMD`. Module `NATIVE` (`generate_native_pic`, for a whole program and for an attempt of a session;
  the text comes by its name, `HELDTEXT`) dispatches on the target's emitter.
- `pa68c --target=T` and `pa68nc --target=T` select a target by its triple (the default is the host, `PA68_TARGET` in
  the Makefile); `pa68nc` holds the assembler and linker commands per target. The Rust system layer `rt/sys` is the
  per-OS part of the runtime, and the collector's address width is a named target constant.
- A port adds a `Target`, an emitter module, an alternative in `NATIVE`, a case in `pa68nc`, and `cfg` branches in the
  system layer.

| Target | Emitter | Status |
|---|---|---|
| `x86_64-linux-gnu` | `AMDSYSV` | the corpora, the stage ladder and the collector (2026-11-07) |

### Slice S5: debugging information

**In short.** The text carries a DWARF line table and call frame information: `gdb` breaks at source lines of the
program and of the prelude, and backtraces walk native frames (`tests/tools/dwarf-check.py`).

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

### Names in the emitted texts, and what writing them cost (X79)

**In short.** Names of files and modes reach the emitted texts in strings and comments, escaped by one routine per
emitter; the way they were once written cost a third of what the stage-0 compiler asked of the system.

The emitters write names into a program's text: of its files (for the positions of failures and for the debugger), of
its modes (in their descriptors).

- Between the quotes of a string a quote and a backslash are escaped and a newline is written by its escape, in the
  assembler text (`quoted`) as in the C text (`q`), and in the C text every other control character (below 32, and
  127) by three octal digits (X117: a carriage return ended the line for the C compiler; the assembler takes them as
  they are); in a comment a newline becomes a blank, and in a comment of the C text the mark that ends a comment is
  broken up.
- Until X79 `quoted` did not quote (its backslash was a string of two characters, which no character equals) and the C
  emitter put names between quotes as they were: a program in a file with a quote in its name was neither an assembler
  text nor a C text.
- `tests/tools/names-check.py` (in `make check-native-run`) runs a program whose file has a quote, a backslash, a
  blank, a newline, a carriage return, a tab and the characters 1 and 127 in its name, in a directory called
  `starred*`, on every engine.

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

What writing the text still costs: the comment behind every instruction of the native text is put together from strings
with the unit's path, up to 7 % of a compilation, and the emitter's `line` takes about 150 instructions for every
character it copies.

### Frames by name (M3b)

**In short.** A frame that is no activation (the program's, a static module's) is taken by its symbol; only
activations are reached by walking static links.

A load, a store, a closure's static link, a jump and the age of a frame so many static links up take the frame of a
routine that is no activation (the program's, a module's of the static form) by its symbol, `leaq pa_gN(%rip)`
(through the GOT for an earlier attempt of a session), and walk the chain (`movq (%r), %r` a link) only over
activations (`frame_into` in `amdsysv.a68`): a static frame is elaborated at most once in a run, and above it lie
static frames only. The compiler's own native text walked 87 165 links before (32 890 walks, up to 35 deep, nearly
all ending in a module's frame). `tests/tools/byname-check.py` reads the decision from the native and the C text;
a build that writes a pattern into the static link of every static frame (`plan/scratch/m3/poison_m3b.py`) runs
the whole check as the tree does, so that link is read by nothing: what separately compiled modules need.

### Objects of modules compiled for linking (M3)

**In short.** A packet compiled with `pa68c --module` writes its own routines under its module's key; the symbols its
interface promises are aliases of its frame's slots and its routines.

A packet compiled for linking (`pa68c --module`) writes its own routines only, under the key of its module (its base
name): `pa68m_KEY_module` (the module's routine, mode `PROC VOID`), `pa68m_KEY_postlude`, the frame `pa68m_KEY_g`, and
for every declaration its interface carries (place K) the alias `pa68m_KEY_sK` of its slot in the frame and, for a
routine, `pa68m_KEY_pK` of its routine; `pa68m_KEY_register` registers the frame, its map, the positions and the units'
names with the runtime's registry, and `pa68d_KEY_DIGEST` is the digest's symbol. The module's routine has its places as its
first slots: the definitions of its outermost range, ranked by position, the interface's ranks alike (the scope pass's
`env_of_decl`: the control of a loop and the identifier of a conformity alternative are no definitions of that range; a
DPAR FOR's control, a parameter of its body, took a place until X201, and the body's slots were numbered without it).  The standard environment is the
program's: the object reaches its routines and frames by the program's names (`pa_rN`, `pa_gN`) and its slots by
`pa_sN_K`, which a program with external units defines.  Positions carry the key (`node + key * 2^21`).  A program
with external units reaches their slots through the aliases (one instruction, as a slot of its own frame), calls their
routines by their symbols with the module's frame as the static link, gives an external module its leader's frame as
its static link (it takes that frame's age, LB 3.6.2.c; none: a fresh one), registers every object first in its entry
and refers to every digest's symbol.  (X222) An object compiled for linking registers its checks by its key
(`pa_x_register_checks`), and an object that holds code of a unit compiled under other checks than its own (a routine of
a module compiled for itself put in place, a bound of a mode it declares) the ranges of that unit's nodes
(`pa_x_note_apart_checks`; through C, a text with such units makes `PA_CHECK_*` a function of the node a helper is
given): the runtime's helpers ask the checks by node (`pa_x_checks_apart`: an object's ranges found by halving, then the
key), only where some code has other checks than the program's, and only where the value would fail (a helper tests
the value first). The vector kernels' helpers (the library's whole-row work and its offers to a device) are given the
node of their hole too: a library module compiled for itself sums under its own checks.  The units' names in an object of a module are the program's (`pa68n_KEY`, which a
program with external units defines with the name it found), and the object holds the descriptors of the modes its
own text names, and those they name (a program, a session and a whole compilation hold every mode's): 2 KB where it
held 237 KB of relocated descriptors, which the loader touched at every start of every program that linked it.  The C emitter does the same with aliases of functions and variables
(`__attribute__((alias))`) and slot symbols set by the assembler at the offset of the slot in the frame's structure.

### Position-independent mode (the JIT's objects, X6b)

**In short.** An attempt of a session (`doc/repl.md`) is emitted position independent under a symbol prefix of its
own; the whole-program text is unchanged by it.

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


## Part 2: Frames, starts and what a call costs

### The routines a program needs (X78)

**In short.** Only the routines a program can reach get a body (`needed_routines` in `src/ir/ir.a68`); every other
routine is its name before a jump to a failure, so a wrong "not needed" is loud at its first call.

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

### What a start costs (X96)

**In short.** A program that prints one line starts in under a millisecond; the time went into the runtime core's own
start, which now elaborates only the units its exported routines need. `make check-start` bounds the page faults and
the time of a start.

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

A wrong "not needed" cannot stay quiet.

- The text names the units it elaborates and why (`/* pa68 core: elaborated: PLATFORM BIGNUM REALMATH REALMATHL
  NUMTEXT; not elaborated: STANDARD GA68 */`, then for each the place that needs it), and the recipe of `rtcore.c`
  compares that line with `RT_CORE_UNITS` of the Makefile: a core that comes to need the prelude (a routine that
  applies something of it: then every start pays for the prelude twice) or loses a unit stops the build, with the
  place.
- A routine of the core that read a slot of a unit left out, or named a routine left out, would not compile (the
  frame's layout and the routine are not in the text).
- And the recipe of the runtime library compares what its C objects call of the core with what the core exports: a
  helper of the ABI text that calls a routine the core does not hold stops the build, not the link of the first
  program.
- The rule is tried on small cores of their own (`tests/core`, `tests/tools/core-check.py`: units that are read, a
  unit that only the elaboration of another reads, a unit left out between two that are needed, a module whose
  elaboration sets what its routine reads, a core that needs the prelude, one that exports nothing, one that fails and
  names its place), which are compiled, read, linked beside the real core and called, with the optimiser too.
- The stage-1 compilers write the bytes of stage 0's core. The native emitter writes no core and keeps every routine
  under `--runtime`.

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

`make check-start` holds the slice's checks: the constants; the rule on the small cores and on the core itself; the
reader of the platform record against a model on generated systems (`tests/tools/platform-check.py`: what machines
report and what they might; the record read once a process; the record of the prelude on every engine against the
model's reading of this machine); and `tests/tools/startcost-check.py`, which starts a program that does nothing, one
that prints a line and one that asks a library module, natively and through C, 300 times each beside a C program that
does nothing, and bounds the page faults of a start above the C program's (220 since X97; they are 94 to 155, were 787
to 809 before X97, and over a thousand starts of one executable they scatter by 7 to 10) and its least time as a
multiple of the C program's (3.5 since X97; it is 2.0 to 2.3, 2.2 to 2.4 inside a whole check, was 3.7 to 3.9 before
X97 and 11 to 12 before X96).

- The build before X96 fails all twelve bounds, and so does the build before X97. The time bound has room on purpose
  (time depends on what else the machine does): a loss of 0.1 ms without a page fault passes it, a loss of half a
  millisecond does not.

- A program with C holes carries a table of their symbols (`.data.rel.ro.pa68_holes`), so that the linker resolves every
  one, also of a hole in a routine nothing calls (`doc/foreign.md`). The table stays in the executable, and the loader
  relocates a word of it for every hole at every start, called or not.

### What a prologue clears (X95)

**In short.** A prologue clears the frame's header, declaration slots and scratch areas, and in the value area only
the cells of values the collector may read; short runs by vector stores, a run of four kilobytes and more by one
string store. `tests/tools/clears-check.py` holds the rule against the text.

A frame is taken as cells of sixteen bytes from its base.

- The prologue of a routine with a frame of its own clears every cell of the header, the declaration slots and the
  scratch areas, and in the value area the cells in which a value lies that the frame map names: a value that may hold
  a pointer, which the collector reads at any poll. No other cell is cleared; every other value is written before it
  is read.
- A run of adjacent cells is written out as vector stores (`movups %xmm15, n(%r12)`; `%xmm0` to `%xmm7` carry the real
  arguments) up to sixteen of them, a longer run is a counted loop of four stores a turn (`%rax` up to `%r11`, both
  free in a prologue) with what is left of a turn written out behind it, and a run of 256 cells and more (four
  kilobytes) is one string store (`rep stosq`, with the two argument registers that it takes kept in `%r10` and
  `%r11`).
- But a run of one or two cells of the value area is cleared word by word: a `movq $0` for every word of it in which a
  value lies that may point, as before X95 ("Words or vector stores" below). The text stays legacy SSE (X87).
- Three forms and one exception, each for a measured reason: the rule was chosen by one table of compilers that had
  each candidate (words for short runs or none; gaps of 8, 16 and 32 cells between runs closed or not; the string
  store for long runs or not), beside main's.

What went with it: the rule that cleared a frame whole where the values that may point were at least half its
value area (the fourteen scratch words counted with them, so a routine with a value area of up to 224 bytes
was always cleared whole), the `movq $0` for every word of a value of three cells and more, and the string
store (`rep stosq`) for every block of more than 512 bytes (it stays for a run of four kilobytes and more).

A bare routine (X21) clears the cells below its scratch areas and nothing else, as it did: no collection can
come while it runs, so the collector never reads its frame and neither its scratch areas nor its values need
zeros; its header and slots are cleared for the program. A thunk clears nothing: it copies its arguments into
its frame and has no frame map (the task record roots what it holds). The frame of a program and of a module
that is elaborated once is static storage, and a frozen environment is a block of the heap: both are zeros
when they are made, and no prologue makes them.

The measurements behind the forms (Zen 5; routines written as the emitter writes them, a body that loads eight
of the cleared words and writes and reads eight more; nanoseconds a call of a leaf, the least of five rounds):

| bytes cleared | 64 | 128 | 256 | 512 | 640 | 1024 | 2048 | 3072 | 4096 |
|---|---|---|---|---|---|---|---|---|---|
| vector stores written out | 1.8 | 2.2 | 3.4 | 4.8 | 5.6 | 8.8 | 15.7 | 21.6 | 29.6 |
| a loop of four stores a turn | 1.8 | 2.4 | 3.5 | 4.8 | 5.6 | 8.8 | 15.7 | 21.6 | 27.9 |
| `rep stosq` | 4.5 | 10.9 | 11.7 | 12.2 | 12.7 | 13.9 | 16.0 | 37.0 | 39.9 |
| `rep stosq`, a body without the loads | 3.7 | 10.6 | 10.9 | 11.0 | 11.2 | 13.1 | 14.8 | 20.1 | 25.0 |

A string store costs ten nanoseconds whatever it clears up to a kilobyte and is level with the stores at two;
loads of the lines behind it wait from three kilobytes on (the comment of step 3 had the stall right and its
size wrong: below three kilobytes the price is the start alone). `rep stosb` is the same within a nanosecond,
aligned stores (`movaps`) are the same as unaligned ones, and non-temporal stores take 150 to 380 ns. The
loop is as fast as the stores written out as a leaf and in a recursion like fib; in a recursion 800 deep a loop
over the nine to sixteen cells of a small routine's header and slots cost a nanosecond of eleven a call, which
is why runs of up to sixteen are written out (written out up to 32 the deep recursion is no faster and the
compiler's text 1.7 % longer; up to eight, 0.7 % shorter).

A long run, by a compiler that has each form (one value of so many kilobytes of which every word may point, in
the frame of a routine that calls itself; nanoseconds a level, main / a string store from 1024 cells only / the
rule):

| one run of | as a leaf | 30 levels deep | 300 |
|---|---|---|---|
| 8 KB | 112 / 117 / 102 | 58 / 62 / 54 | 77 / 70 / 75 |
| 16 KB | 187 / 230 / 178 | 97 / 118 / 93 | 129 / 134 / 127 |
| 32 KB | 341 / 332 / 332 | 185 / 177 / 178 | 230 / 227 / 228 |
| 64 KB | 653 / 641 / 641 | 437 / 434 / 429 | 438 / 433 / 433 |
| 128 KB | 1272 / 1262 / 1262 | 853 / 852 / 852 | 912 / 916 / 917 |

At four kilobytes the string store is level with the loop; at eight and at sixteen it is ahead as a leaf and
thirty levels deep (with a string store from 1024 cells only such runs are 6 to 23 per cent behind main, with
one from 512 cells the run of eight thousand bytes still is), and three hundred levels deep the two are level:
so the rule has it from 256 cells.

Whole or cell by cell, on 900 routines (frames of 256 to 4096 bytes; the words that may point first, last,
spread evenly or in rows of five; an eighth to all of the words): the stores that cover the words that may
point are never more than the stores of the whole frame, and a word cleared by itself is a store as well and
longer in bytes, so covering stores are never slower than either of the two ways before:

| frame, the words that may point | whole as before | whole by vector stores | word by word | covering stores |
|---|---|---|---|---|
| 512 bytes, rows of five words, an eighth | 5.8 | 5.3 | 3.6 | 3.4 |
| 512, rows, half | 5.3 | 5.4 | 5.2 | 4.4 |
| 512, spread, three quarters | 5.3 | 5.3 | 6.4 | 5.5 |
| 640, rows, an eighth | 13.4 | 6.2 | 3.6 | 3.4 |
| 640, rows, half | 13.4 | 6.6 | 5.7 | 5.0 |
| 640, every word | 13.5 | 6.2 | 9.0 | 6.7 |

Words or vector stores (the review of X95).

- As first built every cell was a vector store. The review found a routine whose frame of 3936 bytes holds names
  standing apart (85 cells; 13 cells and 99 words before) a fifth to a third slower in a recursion 30 to 100 levels
  deep, and faster as a leaf.
- Followed up with the routine's clearing replaced by hand in its native text and every other byte of the program in
  its place: it is neither the bytes cleared nor where the code lies.
- Where the frames of a recursion lie in the second-level cache and not in the first (30 to 300 levels of two to four
  kilobytes), a vector store costs more than two stores of a word: the same cells cleared by two `movq $0` each (157
  stores for 85) took 20.3 ns a level for 24.3, and 36 for 21.7 as a leaf.
- Why, nobody here can see (no counters): at one frame size the same vector stores were as fast as the words when
  written as `movdqu`, at another nothing of that helped and only words did.
- So the form is chosen by what was measured at both ends: a string or a row (five words in three cells) is faster by
  vector stores as a leaf and in a recursion alike; names (one to three words in one or two cells) are faster by their
  words in the recursion and slower as a leaf.
- Closing the gaps between such cells instead (clearing the cells between two cleared ones, up to 8, 16 or 32 of them:
  one long run and no words) clears twice the bytes of such a frame and was the slowest of the candidates on them, and
  with gaps of 32 cells also on the review's routine whose loop runs no turn (12.0 ns for 9.5); words and closed gaps
  together are no better than words alone.
- The frames of a routine that calls itself to the depth given, by compilers that have each rule, nanoseconds a level,
  main / the rule (a million levels a figure, the least of seven turns of two fresh copies of each executable):

| the frame | 1 level deep | 30 | 100 | 300 | 1000 |
|---|---|---|---|---|---|
| names apart, 1200 bytes | 15.8 / 12.9 | 9.2 / 7.5 | 10.9 / 8.9 | 11.4 / 9.4 | 12.2 / 10.1 |
| names apart, 2112 bytes | 17.7 / 17.7 | 11.6 / 11.6 | 12.5 / 12.6 | 11.3 / 11.1 | 17.7 / 18.3 |
| names apart, 3936 bytes | 27.2 / 27.2 | 19.6 / 19.4 | 18.2 / 18.0 | 24.2 / 24.3 | 30.5 / 30.6 |
| names apart, 7584 bytes | 46.3 / 46.2 | 36.1 / 34.1 | 30.4 / 29.2 | 55.5 / 55.2 | 57.4 / 57.5 |
| strings apart, 2080 bytes | 18.5 / 11.9 | 11.1 / 7.3 | 11.4 / 8.6 | 11.4 / 9.0 | 13.6 / 10.2 |
| strings apart, 3872 bytes | 23.0 / 16.7 | 13.4 / 11.8 | 13.6 / 13.9 | 13.9 / 14.2 | 18.9 / 16.2 |
| strings apart, 7456 bytes | 38.9 / 26.2 | 22.2 / 19.6 | 21.9 / 19.0 | 43.2 / 27.2 | 47.3 / 35.9 |
| strings, then plain values, 1344 bytes | 14.8 / 11.2 | 8.8 / 6.2 | 9.2 / 6.6 | 9.4 / 6.8 | 9.7 / 7.2 |
| strings, then plain values, 2448 bytes | 18.1 / 15.4 | 10.3 / 9.1 | 10.6 / 8.8 | 10.6 / 9.1 | 15.9 / 9.9 |
| strings, then plain values, 4656 bytes | 30.0 / 20.9 | 17.2 / 13.3 | 17.2 / 14.6 | 19.6 / 14.7 | 27.3 / 17.2 |
| strings, then plain values, 9072 bytes | 53.8 / 35.1 | 29.7 / 20.1 | 29.3 / 19.5 | 38.1 / 30.5 | 45.0 / 35.6 |
| strings, 1104 bytes | 26.5 / 13.7 | 13.8 / 8.1 | 14.8 / 8.6 | 15.2 / 8.8 | 15.6 / 9.8 |
| strings, 1968 bytes | 28.8 / 20.9 | 15.5 / 13.0 | 15.3 / 14.2 | 15.2 / 14.1 | 17.9 / 16.3 |
| strings, 3696 bytes | 57.9 / 35.1 | 30.9 / 20.0 | 32.5 / 19.8 | 34.2 / 23.8 | 40.4 / 30.2 |
| strings, 7152 bytes | 90.8 / 63.7 | 47.2 / 34.6 | 47.4 / 33.8 | 60.5 / 51.8 | 59.7 / 52.4 |

its row furthest behind main is names apart, 2112 bytes, at 1000 levels: 18.3 ns for 17.7 (3 %). 59 of the 75 figures are more than a twentieth ahead of main.
The price is the leaf's gain on frames with names apart (the first column of the first four rows): such a
routine is as fast as before as a leaf, where vector stores had made it a seventh to a fifth faster.

The stage-1 interpreter (the review's third finding), and a caution for every small figure here.

- Fresh copies of one executable differ: four copies of one interpreter took 3.65, 3.67, 3.88 and 3.88 s, each within
  0.03 s over four runs in turns (a copy is other pages of memory behind the same bytes; the length of the name does
  nothing), and one, three and five bytes of filling before every routine move main's text between 3.52 and 3.63 s
  (the emitter aligns loop heads and no routine's entry).
- So two executables are compared by the least of several copies, and a difference of less than about a twentieth
  between two single files says nothing about the code.
- By that measure the interpreter of main's sources, built natively with the optimiser, runs an interpreted recursion
  200 levels deep in 2.60 and 2.44 s and calls without depth in 2.57 and 2.45 (main's emitter / the rule's; the least
  of three copies): it is faster with the rule.
- When the review measured it, it was some per cent slower (3.56 and 3.64 s, 3.42 and 3.47), and what it paid was one
  routine: `hole` of `src/engine/interp.a68` held the temporaries of every hole of the prelude in one frame of 142
  kilobytes and was entered for every operator of the interpreted program; main cleared that frame by one string store
  of 138 kilobytes, the rule cleared 109 of them in 492 runs, none of which was long enough for a string store but
  one.
- With main's clearing put back by hand in that routine alone the interpreter ran faster than main's (3.43 s for
  3.50). The rule got no form for that routine's sake: a frame of 142 kilobytes for an integral addition was the
  defect, and X101 has taken the routine apart (the section "What a frame costs"); the figures above are of the
  interpreter behind it.

On programs, by main's emitter and by the rule's (nanoseconds a call unless said otherwise; the one table, taken
under the lock for heavy runs on one processor, two fresh copies of each executable):

| | main / the rule |
|---|---|
| a routine of 448 bytes with a light routine in place three times (X90's review: its copy of 528 bytes had a string store) | 15.0 / 7.4 |
| the same with three more values, with the optimiser and without | 7.5 / 7.4, 12.3 / 12.0 |
| a routine whose loop runs no turn, given a routine of six `whole` calls (X90's review: 55 words cleared) | 9.5 / 7.3 |
| `reduce_int` over 2, 17 and 200 elements with `x + y` | 9.4 / 9.5, 115.9 / 99.4, 531 / 514 |
| fib (38), seconds, with the optimiser and without | 0.48 / 0.48, 0.53 / 0.54 |
| a recursion over rows, seconds | 0.20 / 0.20 |
| a recursion over strings, seconds | 0.30 / 0.26 |
| a recursion 800 deep, seconds (a hundredth of a second is the clock's step) | 0.17 / 0.18 |

The compiler as a program, built natively with the optimiser by either emitter and compiling itself, takes
10.99 s by main's emitter and 10.67 by the rule's (the least of three copies each); its text section is 11075090 bytes for 10606226 (4.4 % more: the stores written out are the
price), and it asks the system for a third of a per cent more storage in a native compilation (the text it
writes is longer; `tests/tools/toolcost-check.py` stays within its bounds). The library's known customers, in the texts of the three programs of `tests/tools/treecost-check.py`:
the routine of the short tree (`tree_real`, 656 bytes) had 17 vector stores and 9 words and is cleared in 23
cells, three words of them by themselves, and so are its copies; `long_tree_real` (512 bytes) was cleared
whole by 32 stores and its copies of 528 bytes by a string store: 27 cells now, the copies 17 to 28;
`serial_tree_real` (3024 bytes) and its copies (to 4320 bytes) had a string store and 22 or 72 words and are
cleared in 54 to 111 cells.

The known price.

- No frame with a run of less than four kilobytes has a string store, and a string store writes whole lines without
  reading them first, and where the stack of a recursion has left the caches that is worth more than its start costs.
- The review's harness, run again on the rule as it is built, says where (a recursion repeated over the same stack,
  frames that were cleared whole before and have no run of four kilobytes; X95's time over main's, on two processors):
  with frames of eight kilobytes 0.92 to 1.01 up to 2000 levels, 1.33 to 1.35 at 3000 (24 MB of stack), 2.1 at 4000,
  2.65 from 5000 to 7000; with frames of four kilobytes 0.85 to 0.91 at 4000 levels, 1.06 to 1.11 at 6000 (24 MB),
  1.42 to 1.52 at 8000, 1.6 to 1.8 beyond.
- So it begins where the stack passes about 24 MB (the last-level cache of a chiplet is 32) with frames of four
  kilobytes and more, and reaches a factor of two and a half (with the rule's first form, which had no stores of
  words, the review read up to two).
- With frames of one and two kilobytes there is no price at any depth (0.62 to 0.88 at 8000 to 80 000 levels; here in
  turns, 20 000 levels: 16.2 ns a level for main's 20.5 at 1104 bytes, 46.2 for 73.5 at 1968).
- The rule clears fewer cells there than the string store did (84 of 123 in the frame of 1968 bytes), and out of the
  caches a line that is not touched is the gain; a routine written by hand whose whole frame is cleared either way
  reads 81 ns a level for the string store and 100 for the loop at two kilobytes and 20 000 levels, which is what a
  frame with a value that may point in every cell would pay.
- With all 128 workers recursing at once a worker's share of the caches is small and a tenth of the depth suffices
  (eight kilobytes, 300 to 1000 levels: 1.07 to 1.24).
- Frames that large are not rare (235 of the compiler's 1144 routines clear two kilobytes and more at every call, 46
  of them eight); what is rare is a recursion thousands of levels deep through them, again and again: the compiler's
  own recursions end at some hundreds of levels, where the stores are ahead.
- No middle rule is built: where the stack is in the caches the string store loses for every frame measured (four
  kilobytes: 29.5 ns for 20.9 at 30 to 100 levels), and the emitter does not know where the stack is. The roadmap has
  the candidates.

Since X129 (the section "One place for what is never needed at once" below) the price is gone where it was met.

- The cells a prologue clears are one run now: the declaration slots and the scratch areas, then the places of the
  values that may point, which lie first in the value area, the plain places behind them.
- So a frame with four kilobytes and more to clear has the string store: of the routines of the two stage-1 tools that
  clear four kilobytes and more at every entry (13 of the interpreter's, 17 of the compiler's) none is without one,
  where 81 of 91 and 98 of 113 were before. And the review's frames of eight and four kilobytes were values, which
  share places now.
- Its two programs, again (`reco_dense_54`, `reco_dense_26` of the review; a frame of 400 bytes now where they had
  8016 and 3984), and the same recursions with the strings held by identity declarations instead (slots, which X129
  does not share: frames of 5120 and 9920 bytes, each cleared by one string store, where the build before had 14 656
  and 29 056 cleared in runs), nanoseconds a level, the build before / X129, the least of three runs on one processor:

| the frame | 1000 levels | 3000 | 5000 | 7000 | 20 000 |
|---|---|---|---|---|---|
| strings in values, 8 KB before | 62.9 / 6.5 | 112.6 / 7.6 | 327.1 / 7.4 | 394.2 / 8.2 | |
| strings in values, 4 KB before | | | | | 221.4 / 8.2 |
| 200 strings declared | 483.4 / 81.4 | 990.6 / 116.5 | 1046.8 / 156.0 | 1066.0 / 188.0 | |
| 100 strings declared | | | | | 707.2 / 145.3 |

(the four-kilobyte rows at 4000 to 20 000 levels: 40.0 to 221.4 / 7.3 to 8.2, and 636.8 to 707.2 / 57.1 to 145.3).
A frame with a run below four kilobytes and a recursion beyond the caches through it pays what X95 measured for
such a run (no price for runs of one and two kilobytes); a frame that clears more is cleared by the string store.

What a program can tell of all this: nothing inside the language.

- Its output and status do not depend on what a frame held before its routine was entered, and the collector reads no
  cell that was not cleared or written.
- (What a C function is given has zeros where no value is whatever a frame held: X100.) A routine with a small value
  area was cleared whole before, so its plain values were zeros until it wrote them, and are what the stack held now:
  a read before a write that the zeros hid would show. Two judges stand for the two halves.
- `tests/tools/clears-check.py` (in `check-gc`) reads the stores of every prologue from the native text and compares
  the cells with the frame map of the same text: it fails where a cell the map names is not cleared, where a word is
  cleared that the rule does not name, where a store lies beyond the frame, where the stores are not those the rule
  writes in their order, where a routine takes its frame in a way the tool cannot read, where the text has a string
  store that is not a prologue's run of four kilobytes and more in its one form, or names a register of more than 128
  bits.
- The routines, bare routines, loops and string stores it reads are counted, and the counts in the Makefile are exact:
  a change of the prelude, of the optimiser or of the four programs moves them, the tool says which, and the new
  counts are written in after reading why.
- And for the slice the whole check, the fixpoints (the compiler built by the poisoning emitter must write the same
  text) and the stage-1 interpreter's check ran on scratch builds whose prologues write a pattern into their whole
  frame before they clear anything, and whose thunks before they copy their arguments (all ones, a one in every word
  of four bytes, and 0x02 in every byte; the reviewer's own with a fourth pattern), with a collector that ends the
  program when it reads such a word as a pointer of a value or as a static link, and under the pattern that no value
  has also in a scratch area (a scratch area holds what an instruction puts there, a minus one among it).
- The collector itself passes over a word that points into no block of the heap, so a cell it read uncleared would
  keep a block alive at most and never show in a test: that is why the poisoned collector says so.
- `tests/run/early_slots.a68` (in `check-opt`) is the one program that tells a cleared cell from an uncleared one
  without a poison: a bare routine reads a slot before the declaration that fills it. `tests/gc/long_frame.a68` is the
  routine with a string store in its prologue: six integral and two real parameters read behind it, under the stress
  mode of the collector.
- `tests/run/frame_values.a68` has the values that are written narrower than a word or in part and read back (truth
  values, characters, the short integers, bits and reals, the truth value of a conformity test, unions with narrow
  constituents, structures with padding, long reals of which ten bytes of sixteen are written, the alternatives of a
  choice).

What is left of a prologue's work. A row declared in a routine gets its zero pattern by a call of `pa_init_d` at every
entry of the routine, reached or not, where a store for each dimension in place would do; `ROWS`'s operators pay it
under `--opt` (`tests/tools/readycost-check.py`). Two forms were proposed and not built: a branch on the stack's depth
for frames of four kilobytes and more, and aligned entries of routines (a prologue's length moves the code behind it).
And a short loop takes 4 to 9 % more where the program's static frame lands on the same low twelve bits as the
elements of the rows it walks at the far end of the data stack (the frame moved by 32 bytes is as fast as before, by
4096 bytes as slow: `build/validation/x89/review/`): a cost of placement, which no code of the emitter makes.

### A frame larger than the margin (X203)

**In short.** Where the native code lowers the stack pointer by more than 64 KiB at once (a routine's frame, a
task's frame, the stack arguments of a call), it goes down a page at a time and touches every page before the next,
from the top down, as `-fstack-clash-protection` does; up to 64 KiB the text is what it was.
`tests/tools/stackend-check.py` holds the text and runs it where the stack ends.

The head of a frame lies at its low end, and a prologue writes it first; a call's stack arguments are stored from
the lowest word up. So a frame larger than the guard below a stack (1 MiB for a worker, a parallel constituent and,
the kernel's gap, the main thread) put its first store below the guard, into whatever is mapped there or nothing:
another thread's memory written, or a fault the runtime could not tell from any other. `sp_down` in
`src/backend/amdsysv.a68` writes every such step:

- up to `probe_margin` (64 KiB, well below the smallest guard) one `subq`, as before;
- in a prologue (a routine's or a task's thunk's: `%r11` carries no argument there) a loop: `leaq -N(%rsp), %r11`,
  then `subq $4096, %rsp; orq $0, (%rsp)` while the stack pointer is above `%r11`, then the stack pointer set to
  `%r11` and that word touched;
- for the stack arguments of a call the pages written out, `subq $4096, %rsp; orq $0, (%rsp)` each, and the rest.

Two other areas below a frame stay one `subq`: the words of a C call's row arguments (32 bytes a row) and the
bounds of a generator (8 bytes a bound) pass the margin only with 2048 row arguments of one C function or 8192 bounds.

What it touches: no frame of the stage-1 tools passes the margin (the largest, 27 648 bytes, the native emitter's
`generate_amd64_sysv`), nor any of the tests' but the five of `tests/limits` written for it (5 of the 1165 programs
of the tests that both builds compile; the largest of the others 21 072 bytes, in `tests/gc/long_frame.a68`). A call
of a routine with a frame of 66 KiB where the large value is never written (16 units of a `DPAR FOR`, against main's
build, seven rounds with the builds in turn, the median; `plan/scratch/x203/cost`) takes 36 ns more at one worker
(388 ns for 352, +10 %) and 74 ns more at 16 (819 for 745, +10 %): the probes touch 17 pages that the prologue then
clears whole, the declaration's slot. Where the value is written (3.9 microseconds a call at one worker) the
difference is +0.6 % and +2.3 %, within the spread of the runs.

A structure is copied a word a line of native text: a program of ten lines that hands a structure of 2 MiB on is 2.2
million lines of native text, for which the stage-0 compiler takes 5 GB, and 10 GB and more than 256 MiB of its stack
where a unit of a `DPAR` takes the structure (the shapes of `tests/limits/recursion_frame_*.a68`).

### The stacks a program asks for (X210)

`PR main stack SIZE PR` and `PR task stack SIZE PR` (D117; `doc/options.md`) say the stacks the code of a packet needs at
least. The compiler takes the largest of each over every unit (`stack_needs` in `src/syntax/compilation.a68`: a unit's
pragmats, and the line `stack main=KIB task=KIB` of the interface a packet compiled apart wrote) and records it in the
program's text, behind the lines the wrappers read, as `pa_main_stack_kib` and `pa_task_stack_kib`; the runtime takes
them weakly when the pool is made (`stacks_from_environment` in `rt/c/pa68par.c`), `PA68_MAIN_STACK` and
`PA68_TASK_STACK` over them. Without either nothing changes. A task stack is the workers' stack size (the guard of 1 MiB
outside it, as glibc lays a thread's stack out) and a constituent's mapping (the size and the guard below it). A main
stack is a mapping of its own (`MAP_NORESERVE`, the guard below it) on which `pa_x_user_task` runs the user task in
the main thread: `main` of a native program (`rt/c/pa68main.c`) and of a C text (`pa_program`) hands it the body that
takes the `setjmp` of `stop` and elaborates the program, and the compiled session an input's entry with its landing
(`rt/c/pa68jit.c`). The mapping is the root fiber's stack: where it ends, X203b's room and the frames of event
routines are a fiber stack's, and the words of its end are the user task's. Its price is one mapping a run; a plain
run takes the old path (`pa_x_user_task` yields 0). Re-executing with a raised `RLIMIT_STACK`, as the tools do
(`src/sysio/ownstack.c`), was not taken: a hard limit below the request cannot be passed, every start would cost two,
the limit is no exact size and is inherited by children, and the interactive engine cannot exec in a session. A tool
(`ownstack.o` defines `pa_stacks_hosted`) reads neither variable for itself: they are the stacks of the program it
runs, which `pa68i` hands its runtime (`pa_x_jit_stacks`) and `pa68run` turns into a depth of calls.

Not done: the reference interpreter counts the calls of a `PAR` constituent along the chain of calls also where a task
stack is asked for; its thread for a started blocking C call keeps 256 MiB whatever the program asks
(`STARTED_STACK` in `rt/c/pa68ffi.c`); and a stage-1 `pa68i` may have made workers for its own compilation before a
program asks for its task stack.

### Where a stack ends in a task (X203b)

Every native object says where its code lies, for the handler of a fault (`may_unwind` in `rt/c/pa68par.c`): a label
`.Lpa_code_lo` at the beginning of its `.text`, written before the routines, one `.Lpa_code_hi` behind everything else
(the read-only data come last, so nothing of `.text` follows), and an entry of `.init_array` that calls
`pa_x_code_ranges` with the two, when the program starts or when a session loads the object. A C text of a program
(not of the runtime core) does the same in one toplevel assembler statement, which the C compiler writes before every
function: `.Lpa_code_lo` at the beginning of the object's `.text`, `.Lpa_code_hi` and the routine that registers in
its subsection 1, which the assembler lays behind every function of the object. No function of the program moves for
it: the first form of X203b put the functions into a section of their own, and a recursion through C was 12 %
slower by their placement alone (fib(38): 141 ms for 126; the machine code the same). The cold parts in
`.text.unlikely` and a C program's `main` in `.text.startup` are not registered: a stack that ends there ends the
program.

The last 16 KiB of every stack are the runtime's (`STACK_ROOM`): a poll, an `AWAIT`, the begin of a group or a
parallel loop entered with less left is the end of that stack (`room_check`; `doc/cabi.md`, "Storage"). The deepest
paths of the runtime below such an entry, measured by a copy of the runtime that paints the stack below the entry
and reads how far the pattern was written over (the programs of `tests/run`, `tests/gc` and `tests/stackend` with
the review's sixty generated programs and its reproductions; natively under the collector's stress mode at 1 and 4
workers, natively and through C at 4 and 128 workers, through C at 1): a collection below `pa_x_collect` 2.4 KiB,
the cancellation point below `pa_x_cancel_poll` 0.5 KiB, a task's landing below `run_task`'s frame (the failure
made, `complete`, the return) 5.1 KiB, a task's ordinary completion 3.2 KiB, from an `AWAIT`, the begin of a group
or a parallel loop down to the `run_task` of a task they run in place 0.15 KiB, the raise of an awaited failure
(`with_note`, `raise_failure`) 1.5 KiB. The room is three times the deepest. Its price: a program that enters a
poll, an `AWAIT`, a group or a loop with less than 16 KiB left fails there with the end of the stack (a task, its
failure; the user task of a program, the program's end), also where the runtime's path would have fitted; that is a
five-hundredth of a shell's 8 MiB stack. On the main thread the room is counted from where its stack truly ends,
which the runtime reads from the system's map of the process when it starts (the band of X203 around the end, a
mebibyte on either side, is where a fault counts as the end, not what is left: the first form counted the room from
the band's top, a mebibyte and a quarter above the end).

Natively every routine that is not bare reads its stack 16 KiB below its frame behind its prologue (`testb $0,
-16384(%rsp)`), so the end of a stack is met there, in the routine's own code, before a helper of the runtime the
routine calls (an allocation, a string joined, a C function, all less deep than that) can meet it below the
routine's frame, where nothing can be unwound. Without it a future nobody awaits whose levels joined strings ended
the program natively in ten runs of ten (the reference interpreter and the C path drop its failure, the program goes
on), an awaited unit of a `DPAR` with a row a level ended it in two of ten, and a compiled session whose input's
recursion made a row at every level ended the whole session in twenty of twenty; with it all three go as on the
reference interpreter. Timed by rounds against main (nine rounds, the least of three runs a round, the median of the
ratios; fib(32), a loop of calls, an allocation loop, 200 starts of a program of one line; one and four workers,
with and without `--opt`) X203b with the probe is within the spread of main on every row (fib 0.976 to 1.000, the
calls 0.987 to 0.999, the allocations 1.004 to 1.012 where X203b without the probe has 1.000 to 1.017; the starts
0.968 to 1.016, with a spread of a tenth either way). Through C the same probe (the instruction as assembler text
where a routine's poll stands) cost fib(38) 3.5 % (117.0 ms for 111.8 without it, 115.0 on main) and is not built:
there the end of a stack can come inside a helper of the runtime, and the program ends (none of the review's shapes
did through C, ten runs of each).

The library's offers go past those 16 KiB: the layer's host part runs the tree kernels on the caller's stack
(`pa_vec_tree_real` and its kin with 44 KiB of frame, `pa_vec_tree_int` with 36 KiB). Of 1023 offers measured, 27
reached 48 KiB and more below `pa_x_vec_offer` and 25 more 16 KiB: a task whose stack ends there ends the program
instead of failing alone.

### The pool's walks over a chain of task records (X206)

The pool asks questions of the tree of task records (`parent` links, a task's depth below the user task): whether a
task is cancelled (at every join, `AWAIT`, task start and poll while an outcome is outstanding), whether a task of
another queue lies below the one a blocked worker waits at through children only (`needed_by`, in every search of a
blocked worker), which sleeper a task just queued wakes (`wake_for`, at every spawn while a worker sleeps), and which
futures a worker runs in place are to be given up (`chain_to_give_up`, `give_up_chain`, at its looks). Before X206
each walked the chain, as long as the recursion is deep, at every asking. A recursion of depth n through `DPAR`
clauses, `DPAR FOR` bodies or awaited futures asked each of them at every level, and since X203b the end of such a
recursion's stack is a failure that comes up through every level, fixing an outcome at each: n squared steps. The
review of X203b measured 9e9 steps of the cancellation test in a run of 79 s at four workers, and at sixteen 2.2e9 of
the wake-ups and 1.2e10 of `needed_by`.

The questions are now answered without such a walk (`rt/c/pa68tasks.h`, included by the pool alone):

- A record keeps its depth and a jump pointer (skew binary: the parent, or the jump of the parent's jump where the
  parent's two jumps span equal depths), so the ancestor at a depth is found in a logarithm of steps (`ancestor_at`).
  The nearest future at or above a task is the task or its owner (X158). `needed_by (t, root)` is: root is t, or
  root is t's ancestor and the nearest future at or above t is root or lies above it.
- `wake_choice` walks sixteen steps as the walk did; beyond them it asks the sleepers instead of the chain: each worker
  that sleeps names its task in a row (`sleeping_on`, stored before its announcement and cleared after the announcement
  is withdrawn), and of the announced sleepers at ancestors of the task that do not lie above the nearest future, the
  deepest is woken; with none, the awaiters of that future. That is the walk's own answer (the walk ended at that
  future: the user task's record is one, at depth 0), so who is woken does not change. Beyond sixteen steps a spawn
  costs a look at every worker's entry and an `ancestor_at` for each sleeper deeper than the best so far: about the
  workers times a logarithm. On the review's shapes of two recursions 10 000 and 20 000 deep that is 24 to 31 steps a
  call at sixteen workers and 160 to 340 at 128 (the review measured 666 on one shape at 128), up to 880 steps a level
  of the recursion at 128 workers.
- The cancellation test notes every task it passes (not cancelled at the count of outcomes fixed it began under), and
  the parent of the task it ends at (no task is more cancelled than one below it), and marks every task it passed
  below a mark (cancelled for good: the test is monotone). A note of an older count still holds where every pass that
  marked since marked deeper than the noted task (the marks log: a stack of the count each pass ends with and the least
  depth it marks, read under a sequence count), or where the passes since are all among the last 1024, each marked one
  depth only (a group's tasks are all children of its creator), and none marked the ancestor of the task at its depth
  (`note_holds`: the passes since a count are found by halving the ring, the newest eight looked at first, the rest the
  oldest first, so that the ancestor at a rising failure's next depth is a step up from the last one). A walk looks at
  no more passes than the depth it began at and 64 (its budget: a note behind more says nothing, and the walk goes on
  up, which costs no more and renews what it passes), and a poll asks the walk once a count (`stops` keeps the answer
  for its task until the count moves). So a failure coming up a recursion asks a step or two a level, and a level of a
  second one coming up beside it asks a step or two for each pass between its ask and the one of the level below.
- A worker's futures run in place form a list of their own (`ip_here`, each run naming the next below it and the
  depth of the deepest awaiter of the runs from it down); a look goes through it only while that depth is no
  shallower than the least depth marked since the worker's last look found nothing, and gives the runs up from the
  lowest upwards in one pass (`give_up_runs`: the loop of X160 went through the whole chain once for every run it gave
  up). Where every run's awaiter lies below the awaiter of the run below it (each future awaited by the task that made
  it: the list is chained, a bit of the link), whatever stops an awaiter stops the nearest one, so a look asks that one
  alone and goes through the list only where it stops. The marks log takes a pass that gives runs up at one below its
  shallowest run: what the runs made.

The record keeps its 240 bytes, 256 with the collector's header, a size class of its own: the first form added five
words and took every task to the class of 384. The sleeper's word and the task's number and worker are 32 bits now,
and the two words of a future run in place share the place of a chunk's step and element size.

The review of X206 found the constant of the first form (F1): with two failures coming up two recursions at once, a
level of either asked with a note as many passes old as levels had risen since the chain's notes were last renewed,
up to the ring's 1024, and looked at each from the asking task (and a look of a worker with a chain of futures in
place went through the whole list at every pass of the other recursion). The cancellation test's and the looks' steps
a level of the review's shapes (two recursions side by side, one failing in its middle, the other at its bottom and
cancelled from the top by the first one's failure), the median and the largest of the runs at each worker count:

| Two recursions through | levels | workers | as reviewed (three runs) | now (five runs) |
|---|---:|---:|---|---|
| `DPAR` clauses | 10 000 | 4 | 36, 3708 | 39, 40 |
| `DPAR` clauses | 10 000 | 16 | 2453, 3031 | 68, 111 |
| `DPAR` clauses | 10 000 | 128 | 84, 94 | 84, 130 |
| `DPAR` clauses | 20 000 | 4 | 1050, 8816 | 42, 308 |
| `DPAR` clauses | 20 000 | 16 | 4958, 11368 | 71, 79 |
| `DPAR` clauses | 20 000 | 128 | 82, 89 | 84, 100 |
| the three in turn | 10 000 | 4 | 9340, 9712 | 22, 22 |
| the three in turn | 10 000 | 16 | 115, 9775 | 20, 32 |
| the three in turn | 10 000 | 128 | 170, 2173 | 25, 79 |
| the three in turn | 20 000 | 4 | 63, 159 | 101, 147 |
| the three in turn | 20 000 | 16 | 78, 182 | 44, 62 |
| the three in turn | 20 000 | 128 | 2078, 2276 | 18, 430 |

The pool's report counts the steps over chains of task records (a test that stops at the task it asks of counts
none; a slot of the ring looked at counts one), and `make check-workers` bounds them at 4 and 16 workers by a
thousand a task queued in the programs of `tests/walks`: recursions through `DPAR` clauses, `DPAR FOR` bodies, awaited
futures and both in turn, that succeed, fail at the bottom, are cancelled while a worker holds a chain of futures in
place, keep asking while a failure comes up another one, or fail while a second recursion fails beside them
(`deep_twomid`, `deep_mixmid`). In a hundred runs of each at 4 and 16 workers they took at most 170 steps a task
(the searches of blocked workers ask `needed_by` as often as they look); the form the review had took up to 6 000 on
`deep_mixmid`, and the walks before X206 5 000 to 100 000. `tests/native/tasks_test.c` holds every answer of the header
against the walk it replaces on random trees (also while a pass marks, before and after its marks: a note written at
an odd count would be taken for a count that the pass's marks already belong to), and the runs given up against the
loop of X160 on chains of awaits one inside the other, chained or not, with every path of the header taken; `tests/native/pool_test.c` holds the place of
every task it runs (a chunk split from a chunk too) and wakes a sleeper forty levels above a task queued, and
`tests/walks/await_unrelated.a68` at two workers that a thread awaiting a future beside it runs none of its tasks.

What is left: a recursion that asks less often than every 1024 outcomes fixed walks its chain once at each such
asking; the test of an `AWAIT` of a future another worker runs still walks the awaiting worker's chain
(`in_dynamic_chain`); at many workers the wake-ups beyond sixteen steps (above) and the searches of blocked workers
(`needed_by`, a logarithm a look: 230 to 400 steps a level at 16 and 128 workers on the shapes above) are the larger
part of the steps. And the time of a recursion without end through `DPAR` clauses at many workers (the review's
`g_dpar_awaited`) is now its sleeps at joins, a million at sixteen workers for 2.3 million tasks (10.7 s; 31 s on
main before X203b, which walked on the way down as well), and the polls while an outcome is outstanding: every
poll of every worker is a cancellation test then.
At 128 workers `tests/walks/deep_dpar_fail.a68` took 1.30 times main's time with the first form, whose polls read
the marks log again at every turn while the count was odd (the review's F4); with a poll's answer kept for the count
1.17 (the first form with that alone: 1.15; the review's own timing, five rounds: 1.53), and `deep_mix_fail.a68`
1.10, then 0.98; at sixteen workers they take a third and a twelfth of main's time (nine rounds natively against
main 2a2ca3ad, `build/validation/x206/f4`). The rest at 128 workers is not explained: every poll of 127 workers is a
cancellation test while the failure comes up.

Against main 2a2ca3ad, timed by rounds under the lock (nine rounds, the least of three runs a round, the median of
the ratios), the pool's ordinary programs natively and through C at one worker (fib in one routine and in two tasks,
a tree of DPAR clauses, a loop of parallel loops summing rows, futures doing a DPAR each, 3000 loops and 200 000
pairs, a million futures awaited) take 0.967 to 1.033 of main's time; at four and sixteen workers the review's
ordinary pool programs are within its timing's resolution of main's (50 ms), and the deep failures take a third to a
fiftieth of main's time (`build/validation/x206/f6`). The review's `dpar_20000_two` at 128 workers takes 0.37 s
where main takes 6.6 s.

### One place for what is never needed at once (X129)

**In short.** Values whose lifetimes do not meet share one place in the frame, a pointer only with a pointer of its
own mode: frames of the stage-1 tools shrink to between a third and a half.

The native emitter gave every value of a routine a place of its own in the frame's value area, laid out in the order
of the instructions, also where two values never live at once (two alternatives of a choice, two statements of a
serial clause): the frame of a routine was the sum of all it ever computes, and the prologue cleared the cells of the
values that may point (X95) at every entry. Since X129 the values that are never needed at once share places
(`value_ranges` and `share_places` in `src/backend/amdsysv.a68`).

*What a value needs.* A value with a place of its own (one that is not read through a base register, not a load or a
store fused with its declaration's slot, not a field read inside its structure: X3, X4) holds its place over the hull
of the points where it is live: its instruction and every point of a path from there to a reader of the place that
does not come to its instruction again.

- The emitter finds them by walking back from every reader over the routine's blocks to the block of the instruction;
  a block the walk meets is one the value lives in from its beginning to its end, also where the walk meets it again
  (a reader's block that a jump back behind the reading leads to, a block that is its own loop) and where it lies
  before the instruction in the text (a jump forward over the instruction and one back behind it lead there).
- So a value read in a loop that it was made before lives over the whole loop, behind its last reading in the block of
  the jump back too. The hull may hold stretches where the value is dead (between two blocks it lives in); it holds
  every point where it lives.
- The readers of a place are the instructions that name the value, those that name a field read inside it (X3: they
  read the structure's place), the readers of a field read through it as a base (X4: the base register is loaded where
  the field is used), and for the row of a slice whose element is read through its address (X4) the readers of that
  address: the collector must keep the row's block while the address is used, and the row may be held by its value
  alone (a row from a call).
- Where the walk comes to the routine's first block (a reader that its instruction does not precede on every path,
  which the verifier does not exclude) or to a label that a nonlocal jump comes to (a jump may come there from any
  call), the value is live in the whole routine.
- Neither occurs today: a jump comes to a label only from inside the label's serial clause, which lies within the
  stretch of every value live at the label, and the optimiser promotes nothing across the blocks of a routine that a
  jump enters; the emitter does not lean on either.

*Who shares a place.* Two values share a place where their closed intervals do not meet (an expansion may write its
destination before it has read its operands) and they are of one class: a value that may point shares with values of
its own mode alone, a plain value with plain values of the same size rounded up to words and the same alignment.

- A linear scan over the intervals in the order of their beginnings gives each value a free place of its class or a
  new one; the places that may point lie first in the value area, the plain places behind them, which the prologue
  does not clear.
- The frame map and the prologue's clearing name each place once, by the first value placed there (`place_head`), so
  that every place the map names holds zeros (the prologue's) or a whole value of the mode the map names there at
  every poll; `tests/tools/clears-check.py` refuses a map that names a place twice.
- A place whose value has died holds a value of its class that the activation wrote there; where it may point the
  collector follows it and keeps its block, as it kept every dead value in a place of its own until the routine
  returned before: a frame keeps alive nothing it did not keep alive before.
- Not shared: the declaration slots (inner routines, frozen environments and the later inputs of a session reach
  them), the frame's head and the scratch areas; and the program's and the modules' routines of an attempt of a
  session (position independent: an attempt is one emission among several, X39) keep a place a value: their frames are
  static storage, entered once, and nothing is gained there.

*What it gives.* The frames of the two large tools that PA/68 builds (natively, with the optimiser; the bytes of every
routine's `subq` and what its prologue clears, read from the text by `plan/scratch/x129/cleared.py`), before and
behind:

| | routines with a body | their frames | cleared by their prologues | frames above 4 KB |
|---|---|---|---|---|
| the interpreter, before | 1239 | 2 329 472 bytes | 1 832 104 bytes | 119 |
| the interpreter, behind | 1239 | 1 060 512 bytes (46 %) | 931 728 bytes (51 %) | 14 |
| the compiler, before | 1166 | 2 618 928 bytes | 2 176 576 bytes | 126 |
| the compiler, behind | 1173 | 973 520 bytes (37 %) | 857 016 bytes (39 %) | 17 |

The largest went most: the interpreter's `run_program` 51 792 → 19 040 bytes (what is left is mostly the 180 routines
that `hole_op` is filled with, declarations), `derive` of the coercer 35 040 → 3552, `link_units` 32 320 → 9152,
`lower` 31 184 → 14 288, `op_foreign` 24 336 → 5632, `hole_wide` 23 760 → 6784; the compiler's `emit_hole` 101 280 →
9952, `generate_c` 89 392 → 15 376, the native emitter's outer routine 80 672 → 18 992, `raw_hole` 59 136 → 5072.

- What the routines entered for every instruction and every hole of an interpreted program clear at every entry:
  `op_const` 4688 → 2128 bytes, `assign_to` 10 096 → 2992, `hole` 4088 → 1888, `copy_value` 2336 → 1184, `fit_as` 1656
  → 1456.
- What all prologues of a run clear (X101's counter behind every routine's entry, the counts of the build before; the
  routines are numbered by the IR, which both texts share): the interpreter on X101's eight programs 26 to 55 GB → 14
  to 35 GB (the program of calls 53.8 → 34.8, the loop of integer operators 43.1 → 25.5); the compiler on its own
  sources 134.7 → 58.4 GB, on a program of one line 10.6 → 4.9 GB.

The time, the least of three fresh copies of each executable in two rounds (the interpreter) or one (the compiler),
every run pinned to one processor, other agents' work beside it (load 4 to 27):

| | the build before | behind |
|---|---|---|
| the stage-1 interpreter: integer operators in a loop | 1.56 s | 1.42 s (0.91) |
| real operators and functions | 1.16 s | 1.03 s (0.89) |
| `LONG INT` and `LONG REAL` operators | 1.34 s | 1.17 s (0.87) |
| strings and rows | 1.94 s | 1.70 s (0.88) |
| `put`, `whole`, `fixed`, a format | 2.05 s | 1.82 s (0.89) |
| a recursion (`fib (26)`) | 1.12 s | 1.00 s (0.89) |
| a `DPAR FOR` over a row | 2.68 s | 2.57 s (0.96) |
| calls of the program's own routines | 2.61 s | 2.43 s (0.93) |
| the stage-1 compiler on its own sources, natively | 11.84 s | 11.24 s (0.95) |
| the same through C | 8.47 s | 7.56 s (0.89) |
| `fib (38)` natively, with the optimiser and without | 0.45 s, 0.45 s | 0.42 s, 0.42 s (0.93) |
| a recursion 800 deep | 0.17 s, 0.33 s | 0.17 s, 0.33 s (1.00) |
| a recursion over rows | 0.18 s, 0.21 s | 0.17 s, 0.20 s (0.94, 0.95) |
| a recursion over strings | 0.26 s, 0.22 s | 0.24 s, 0.21 s (0.92, 0.95) |

The stage-0 compiler on the compiler's sources natively takes 3.9 to 4.0 s of user time where it took 3.6 to 3.9
(the walks), and its largest resident set is 8.51 GB where it was 8.75 (the texts it writes are shorter); the 39
runs of `tests/tools/toolcost-check.py` stay within their bounds, its native compilations 0.4 to 1.1 % below the
page faults they had.

*What checks it.* What a program can tell: a value that shares a place with one still to be read shows as a wrong
value or a failure, and a block that a collection takes while a value or an address in use holds it shows under the
stress mode of the collector.

- `tests/run/places_loops.a68` (with the optimiser in `check-opt`: identities read in loops are the values of their
  declarations, which live over the loop; FOR and WHILE, nested; integers, strings, rows, names),
  `tests/run/places_fields.a68` (a field read inside a structure from a call, a field read through a name, each with a
  value of the same class made before the reading), `tests/gc/places_rows.a68` (the row of an element read through its
  address, held by its value alone, two rows of the mode made before, the second at a poll) and
  `tests/gc/places_classes.a68` (a string where a plain structure of forty bytes lay, a structure whose name stands
  eight bytes in where one of the same size had its name at the beginning) under the stress mode in `check-gc`, also
  with the optimiser.
- `tests/run/places_jumps.a68`, `places_own_loop.a68` and `places_jumps_body.a68` (with the optimiser in `check-opt`,
  under the stress mode with it in `check-gc`, the body's at 1, 4 and 128 workers in `check-workers`) have loops that
  a jump back closes: integers, strings and rows read in the block of the jump with values of their class made behind
  the reading, a block that is its own loop, the same in the body of a `DPAR FOR`, and a jump forward over the one
  assignation of a variable and one back behind it.
- The review of X129 found the first kinds wrong natively with the optimiser (the walk took the end of a block only
  where it met the block first, and a reader's block is met first when the walk begins), the repair the last (the hull
  began at the instruction); since then `tests/tools/a68gen.py` writes both kinds of loop, so every validation's
  generated programs have them.
- What no output shows is held by the texts: `tests/tools/clears-check.py` refuses a frame map that names a place
  twice (and its counts moved: fewer runs are long enough for a loop), and `tests/tools/interpframes-check.py` bounds
  `hole` at 3072 bytes (it has 2048) and a handler at 6144 (the largest has 3904): the build before fails both.
- Planted in a copy of the tree each (`plan/scratch/x129/defects_x129.py`): closed intervals made open at the last
  reader, the walk taken out, the end of a block the walk passes, the end of a block taken only at its first meeting
  and the hull begun at the instruction (each caught by the tests and by the generated programs), a reader dropped,
  the readers of a field, of a base and of the row of a fused slice, the class of a place (pointers among plain
  values, pointer modes by size), the map and the prologue over every value or none, a place never given back, the
  plain places among the others; what no program reaches is said in the script's header (the three guards that make a
  value live in the whole routine, the alignment of plain places, the session's frames).
- Two judges that are no part of the check were run beside: a copy whose native text writes the number of a value's
  instruction into a shadow word of its place and compares it wherever the place is read (`plan/scratch/x129/tags.py`;
  taking the walk out made 71 of the run tests stop there with the optimiser), and X95's poisoned prologues.

*What is left.* The declaration slots keep a place each, and they are most of what the frames still hold
(`run_program`'s 180 routines, the slots of `lower` and of the native emitter's outer routine); two of them could
share where their ranges exclude each other and nothing reaches the slot of an ended range (the routines inside,
frozen environments, the later inputs of a session). A value that lives in a register (X8) still has a place, shared
like any other. The roadmap has both.

Two more kinds of place are not shared: a text put in place at several calls has places of its own at each, and the
slots of a routine put in place stay in the frame of the routine it is put into.

### The scope of a united value (X112)

**In short.** Where every constituent of a union that carries a scope is a name (and the union has at most 30
constituents), the emitter reads the scope of a united value in place instead of calling the runtime.

Where a united value that may hold a name is assigned (or given to a future), its scope is asked.

- The native emitter asked the runtime (`pa_scope_d`: a call, the union's case, the constituent's), also for the
  interpreter's `Value`, which `set_reg` assigns at every instruction: a fourteenth of the samples of the interpreter
  PA/68 builds.
- Where every constituent of the union that carries a scope is a name and the union has at most 30 constituents, the
  scope is read in place now (`names_alone`, `names_mask` in `amdsysv.a68`): the tag tested against a mask of the
  constituents that are names, the environ 8 bytes into the payload, 0 for every other constituent and for the tag 0
  of a union nothing has assigned, which is what `pa_scope_d` answers. 293 of the 755 scope checks of the
  interpreter's native text are read so; a union with a routine, a future or a structure that holds a name among its
  constituents still calls.
- The interpreter PA/68 builds is 1.03 to 1.06 times as fast on the benchmarks of X101 (the integer loop 1.41 s for
  1.50; the bootstrap stage's interpreter is the bootstrap compiler's and does not change).
  `tests/run/union_scope.a68` assigns united values of every kind of scope legally, `fail_union_scope.a68` keeps a
  local name in an outer union.


## Part 3: Storage: the collector and the heap

### The collector (G)

**In short.** The collector is precise: every frame carries a dynamic link and a frame map naming the slots that may
hold a pointer, and compiled code collects only at its polls (`plan/g_design.md`, D34, D35).

Milestone C exits with the precise collector of `plan/g_design.md` (decisions D34, D35; the heap representation is in
`doc/cabi.md`).

- The emitter's part: every frame carries the collector's dynamic link (offset 24) and its frame map (offset 32,
  `pa_mapN`: the declaration and value slots whose mode may hold a pointer, each with its descriptor, plus the scratch
  areas as conservative words); the prologue links the frame into `pa_gc_frame_top`, the epilogue unlinks it, and a
  `setjmp` dispatch after a non-local jump restores the chain.
- Before every instruction that may allocate the code polls `pa_gc_pending` and calls `pa_x_collect`
  (`rt/c/pa68main.c`), which stops the other workers at their polls or parks (`pa_x_stop_world`, `doc/cabi.md`), scans
  the pool's live task records, every worker's chain and data stack, the module and program frames
  (`pa_native_globals`), and lets the collector scan the registered ranges and sweep.
- A loop whose body never allocates polls at its head (`allocates_between`), so a request from another worker is not
  held up by it.
- A routine that calls routines polls where it is entered, after its frame is linked and its slots hold the parameters
  or zero (X28): calls are cancellation points (Foundation 8.6), and a task in a recursion without a loop or a
  generator had no poll at all, so it could not be cancelled and a collector waited for its worker for as long as the
  recursion ran (`tests/run/fail_cancel_rec.a68`, `tests/gc/recpoll.a68`; a recursion of 330 million calls takes what
  it took, 1.5 s).
- Every cycle of calls passes the entry of a routine that calls; a routine that calls nothing ends soon or loops. The
  C backend polls for a cancellation at the same place.
- A routine in which no collection can come has a *bare frame* (X21, `bare` in `emit_chunk`): every instruction is of
  a kind that neither allocates nor polls, calls no compiled code, starts no task and lets no other constituent run
  (`bare_op`); it has no loop and no jump lands in it; and the holes it holds are operations of the plain modes
  (`bare_hole`: `INT`, `REAL`, `BITS`, `BOOL`, `CHAR`, `COMPL`), expanded in place or through a helper of the runtime.
- The allocator never collects (it raises `pa_gc_pending`), and the core compiled through C polls for a cancellation
  only (`pa_x_cancel_poll`), so nothing such a routine reaches can start a collection, and the collector of another
  worker waits for this worker's next poll, which lies after the routine's return. Its frame is not linked into
  `pa_gc_frame_top`, its map is not consulted, and only its header and declaration slots are zeroed.
- Whoever adds an instruction or a hole that may poll or run compiled code keeps it out of `bare_op` and `bare_hole`:
  `tests/tools/frames-check.py` asserts on the native text of `tests/gc/bare.a68` which routines are bare and which
  are not (`make check-gc`); the values a program prints do not show a routine wrongly bare.
- Allocations name their layout: generators, fresh rows, descriptors of names, future results and copies pass the
  descriptor of what they allocate (`pa_x_heap_d`, `pa_x_new_row_d`, `pa_n_row_d_into`); the argument records of tasks
  and the task records are scanned as words.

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

The copy of the tree written out is what a short row enters, and its prologue clears what the routine's clears: it
clears in the same 23 cells of sixteen bytes (`tests/tools/treecost-check.py` reads them; the frame of the copy for `x
+ y` has the routine's 656 bytes, that for a routine of five values 880, and none of the values of a light routine is
cleared: none may hold a pointer).

- Two things had to be so for that.
- A routine with a slot or a value that may hold a pointer is not put in place there: every place it stands in is
  cleared at every call (with the emitter of that day, which wrote a string store beyond 512 bytes, the copy for the
  larger of two reals took 17 ns for a row of one element where the routine takes 9).
- And the call of a copy observes no environ: the call is a closure made at the call, and the emitter gave every
  routine that holds a closure an environ of its own, a new age and the mark of the data stack where it is entered and
  the mark again where it is left (nine instructions, four of them on thread-local words: a nanosecond of the nine
  that a reduction of one element takes, at every node of a tree of at most sixteen).
- A closure of primal scope whose static link is a frame further up reads nothing of the environ of the routine that
  makes it, neither its age nor its frame, and no longer counts; a closure over the frame of its maker counts as
  before.

What the prologue of a copy clears is not always what its routine's clears.

- In a loop of a copy the routine given stands in place whatever it is, as a routine named in a loop does anywhere,
  and the cells of its slots and of its values that may point are cleared at every call of the copy, reached or not: a
  routine with a loop that runs no turn, given a routine of six `whole` calls, takes 7.3 ns a call where it took 3.7
  before X90 (the review of X90 measured 9.0 with the emitter of that day, which cleared the 55 words one by one; they
  are 33 stores since X95); from one turn on the two are the same, because a call clears the frame of the routine
  called.
- The second case of that review went with X95: a frame that was cleared whole grew by the values of a light routine
  across the step at 512 bytes from vector stores to a string store (15.5 ns a call for 12.4).
- No frame is cleared whole now, the values of a light routine are in no cell that is cleared, and a prologue has a
  string store only for a run of four kilobytes and more ("What a prologue clears" above).
- Beside the calls of copies such closures are those of a module's routine where an access clause invokes it, of a C
  routine taken as a value, and of the units of a format text that need nothing of the routine they stand in: a
  routine that holds only these takes no environ either (the routine of a particular program that does nothing but
  invoke its modules, for one).
- The copies of one routine may add a thousand instructions, or four copies where the routine weighs no more than
  that: the loop of the reductions weighs 481, so a compilation can give `reduce_real` four routines for reals and
  four for integers before a fifth is a call in the loop (the tree of at most sixteen elements, which weighs 95, has
  ten).
- The compiler's own text changes with X90 (short routines that take routines stand in place with them, and fewer
  routines take an environ: 0.3 per cent more text through C, 0.2 natively); its time to compile itself with the
  optimiser does not.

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

Under `PA68_GC=stress` a thread that parks beside a worker collecting at every allocation can wait in `park_end` for
that worker's whole loop: the mutex goes back to the collector before the woken thread, and nothing makes the order
fair (`rt/c/pa68par.c`). Only the stress mode meets it.

### Where the heap's memory comes from (X97)

**In short.** The heap maps arenas from the system and cuts them into granules; a block is cleared at its handing out
only where its memory has been used before, and pages go back to the system in one place (`give`). The subsections
give what it costs, what was decided by which table, where it is not better, and the contract.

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
  collection finds unused of a range is the span's again, as if it had never been handed over, and so is what a
  thread's cache holds where the thread ends ("The threads of the collector (X229)", below). A large block is
  taken, cleared and touched under the lock.

#### What it costs now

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

#### What was decided, and by which table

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

#### Where it is not better, as measured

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

#### The contract, and what checks it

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
  2.4 million before); 512 bodies at 128 workers, by the collector's own count of its arenas' resident pages, the
  median of five runs, only against what no schedule brings a correct build to (100000 KiB) and a floor (X240,
  below); rows of names made first and filled later (29 100 page faults; 37 800 left as the system gave them, 25 800
  before); and the largest resident set of six shapes of free storage in pieces (`tests/native/pieces.c`, linked with
  the system layer: the collector as first built is beyond all six bounds, the build before X97 beyond four).  Before
  them it runs `tests/native/resident.c` (the count proven, X240) and `tests/native/workers.c` (128 threads at the
  collector's interface held to the pages under what they made, X240).
  `tests/tools/startcost-check.py` bounds a start at 220 page faults above a C program's and at 3 times the C
  program's start of the same turn (the median over the turns, since X185: 2.0 to 2.4; until then 3.5 times by the least
  times); the build before fails all twelve bounds.
- `plan/scratch/x97/defects_x97.py` plants 79 defects in copies of the system layer, each run against these checks:
  76 are caught (75 by the unit test, 33 by a run), every "not cleared when taken again" and every "taken for zero
  pages where the system did not take it" among them by a run under the stress mode (`tests/gc/reused.a68`,
  `tests/gc/locked.a68`) as well as by the unit test; the three that are not are named with their reasons (an
  addition to the heap's account lost between two threads now and then; a stale word that marks a block that is
  free; a fresh block of a class cleared where it is only to be touched, which writes the same pages).

The report of `PA68_GC=verbose` says at its end how many KiB of arenas are mapped, how many are kept free, and how
many were given back to the system in all. Of the programs of the bootstrap stage only `pa68i` holds this collector
(for the programs it runs); the others take their storage from the bootstrap compiler's library.

`PA68_GC=resident` (X240) makes the collector count the pages of its arenas that the system has resident, one by one
(`mincore`, from the page tables), before it gives granules back (the only place where that count falls) and at the
end, and say at the end the most it saw: `pa68 gc: the arenas' resident pages: N KiB at the most, M KiB at the end, K
KiB of arenas mapped, L looks, 0 refused; Q KiB live at a collection at the most` (`pa68_gc_resident` gives the
figures to C).  Between two looks pages are only added, so the most is exact where the collector gives back with the
world stopped (at a collection); where it gives back in the allocator (the owe rule: zero pages taken while used
granules lie free) the other threads go on handing out blocks while it looks (about 50 microseconds over 224 MiB of
arenas), and what they write between the look and the giving back is in no look: the most may be short there by that
much.  It is not made exact there (that would stop the threads in the allocator for a mode of tests); the checks
that read the count give back at collections where threads run, and by the owe rule with one thread.  The count is
exact also where the system makes pages resident on its own (a huge page around a page that was touched), and it
counts a page that was read and never written (the system's page of zeros is mapped there).

Why the collector counts for itself: the system's own count of a process's resident set (`getrusage`, `wait4`: the
largest resident set) is kept per processor in batches of 256 pages and read without what has not been carried over
yet.  It is short by up to a megabyte for every processor the process's threads touched pages on: 128 threads pinned
one to a processor that touch 800 KiB each read 10 MB of 105, free ones 58 to 90; one thread that stays where it is
reads it to a megabyte, and one that writes 100 MiB and moves to the next processor every 200 pages read 10 MB of 104
(the review of X240, `build/validation/x240/review/work`).  How much is missing
depends on where the threads ran, so the reading rises with the machine's load (a quiet machine reads least).  The
high-water mark of `/proc` (VmHWM) is no remedy: it is taken from the same count where pages go, so once anything has
been given back it is what was resident then, not the most (it read 42.7 MB at the end where the arenas alone had held
45 before).  And a program that a Python helper starts reads at least the helper's own resident set, which survives
the `exec` (about 11 MB: heapcost-check's rows through C hold 6.6 to 6.9 MB and read 9.5 to 11.7).  The program of 128
workers in heapcost-check read 11 to 45 MB where it had 55 to 67 MB resident (`build/validation/x240`).

What the count of a program of many workers follows is its schedule as much as its collector: what is live at a
collection is what the bodies in flight hold, and the allowance is two live heaps beside it, so the program's count
was 43 to 46 MB (medians of five) where it had its processors, 45 to 55 MB beside 128 spinning processes and 26 to 35 MB
confined to few processors, and a cache that keeps its class's whole free list read 28 MB confined to one (the
review of X240).  So that program is bounded only by what no schedule brings a correct build to: it holds at most 30
MiB at a collection (128 bodies with all forty rows; measured 15 to 18 MiB at the most) and the allowance is two live
heaps beside it, so no more than about 90 MiB are handed out at once (where few bodies are live, the allowance's
least, 16 MiB, decides: a few megabytes); its bound, 100000 KiB on the median of five runs, lies above that and below
what the program writes when nothing is collected (121 to 122 MB under every condition measured), so it sees a total
loss of reuse as well as pages beyond everything written.  A partial loss it sees only where the program has its
processors: an allowance fifty times too large reads 119 MB there and 86 to 105 MB confined to one processor, where the
check's rows and pieces, whose figures follow no schedule, are what catch it.
`tests/native/workers.c` makes the figure the collector's alone.  Its 128 threads make blocks of twenty classes (every
class but one: the smallest, the largest and those that do not divide a page), twice a refill's worth and one more each,
and a large block; drop every second block, a collection running with every thread waiting at a barrier; make as many
again (the class's free list holds exactly that many, in whole refills: not a page may be added); drop two classes
whole, and a collection empties their spans; make a refill's worth and one more of the class nobody had (new spans on
the used granules) and of a class whose list is empty (ranges of spans carved before, later payments).  The program
works out the pages under its blocks from their addresses, and the collector's count must be that at every step,
whatever the number of processors and the order of the threads (they decide which blocks a thread gets, never how many
pages lie under them); its arenas reach the fifth, past its first 128 MiB.  `tests/native/resident.c` proves the count
first, in four runs: four arenas filled 136 MiB into the fourth and the owe rule's giving back; a collection's giving
back of what was idle (each most seen only by the look before that giving back); collections after it and a rise of
the count again, with the most kept at every look; and sixteen threads with the report's last look under the lock.
Each shape stands there because a review found a defect that only it shows (`build/validation/x240/review2`).

### The collector's domains (X172a)

**In short.** A block's memory comes from one of several domains: the heap (0), `VEC` storage on the host (1), and a
library's shared memory (2 and up), which the collector never reads or writes but through the library's fill.

A block's memory comes from one of several *domains* (`plan/x172_design.md`, section 4).

- Domain 0 is the heap as the sections above describe it.
- Domain 1 is `VEC` storage on the host: spans of its own whose granules come from the heap's arenas and go back to
  them, so that "does this row lie in `VEC` storage" is answered by `lookup` for a row in host memory too (the C path,
  a device with memory of its own, a small block); its bytes count toward the heap's account and allowance (its own
  account says how much of the heap's is its, and its allowance is the heap's).
- Domains 2 and up are the shared memory of a library of devices, registered by the layer (`pa68_gc_domain_new` with
  three entries of the library's: `map`, `unmap`, `fill`).
- Each domain has its own free lists, account, allowance and report, and a *source* of granules (the free runs, the
  arenas: the heap's for domains 0 and 1, the library's for the others); a span knows its domain, and the span map and
  `lookup` are the ones they were.
- The heap's own paths keep their form: a library domain's block is handed out by a routine of its own, which `alloc`
  calls only for such a domain.

A library domain holds blocks whose layout holds no pointer, and the collector neither reads nor writes inside them:
no header is written (nobody reads it: such a block is never scanned), `mark_ptr` marks it without queueing it, its
free blocks are kept on stacks of the collector's (no link in the block), and what is cleared at the handing out or
filled in the mode that fills is written by the library's `fill`, which moves no page (in shared memory the host's
first touch decides where a page lies).

- Where a library's fresh memory is not zero, every granule it gives counts as used and is cleared. A library's arenas
  double from the size the layer gives to 1 GiB and no further; where the library refuses one, half the size is asked
  for, in whole granules, down to what the block needs.
- A library domain gives no granule back; it gives a whole arena back through `unmap` once nothing has lain on it
  through eight collections, and never asks again for one the library refused until something has lain on it (where
  the pattern was written into it before it was offered, every granule of it is a used one from then on); its free
  runs are never joined across two arenas (a library's arenas may lie side by side).
- It keeps its first arena and its newest one whatever lies free in them, by decision: the newest is where the next
  blocks are cut from, and giving it back would have the library map one again at the next allocation, with a
  collection called for before it (the reserve); the price is up to the newest arena's size a library (32 MiB with the
  layer's first size of 32 MiB and nothing grown, more where the arenas have grown).
- A mapping of its own that the library refuses to take back is kept, counted as mapped, and taken again (cleared) by
  the next block of its own that it holds. An arena or a block mapped by itself that the library refuses makes the
  allocation yield null (the layer then takes domain 1); the domain goes on when the library gives again.
- The library's entries are called while the collector changes its tables (under the allocator's lock once there are
  worker threads, and during a collection): an entry must not call the collector, and the collector's entries for the
  layer end the program with the reason where one does.

A collection is due at the first of: the heap's allowance (D44's rule, over the heap's and domain 1's live bytes); a
library domain's allowance (the smaller of `growth` times its live bytes and half of what its devices' budgets leave
beside them, at least the smaller of 16 MiB and a quarter of the budgets, and at least a granule, 256 KiB, so that a
budget below a megabyte does not call for a collection at every block; without a budget D44's rule); the mapping of
anything beyond a library domain's first arena, an arena or a block of its own (its reserve: the next poll collects
before the library is asked for more); a request of the layer (`pa68_gc_want`).

- The allocator itself never collects (X21). A collection marks and sweeps every domain, and each takes its allowance
  from its live bytes afterwards.
- A new budget lowers a library domain's allowance at once (and calls for a collection where the domain has taken as
  much since the last one) and raises it at the end of the next collection: the poll's flag is shared with the pool,
  which raises it for cancellations of its own and lowers it only where nothing wants it, and the collector lowers it
  only where a collection ends, so the flag and `pa68_gc_due` agree after a new budget either way.
- `PA68_GC=stress` collects after every allocation in any domain; `PA68_GC=poison` fills what a collection frees in
  every domain (through `fill` in a library's) and checks every source's account at every collection, the marks
  against the contents too (a granule marked zero pages is not cleared when a block is handed out there: the heap's is
  read, a library's must not lie in an arena the pattern was written into); `PA68_GC=verbose` reports every domain at
  each collection (live, allowance, mapped, the cause: the heap's allowance or a domain's, a reserve, a request of the
  layer, and "requested" for a collection the collector did not call for: the watcher, a cancellation's poll, a
  driver) and at the end (peak, allocated, given back, refused mappings kept, collections by its allowance and by its
  reserve, the library's refusals, the collections requested).
- What a collection frees in a library domain is listed for the layer (`pa68_gc_take_freed`) and put to no other use
  until its entry is taken: an entry never names a block in use nor memory the library has been given back (a block of
  a class is free again when its entry is taken, a block of its own and its mapping at the next collection, an arena
  whose blocks are listed is not given back).
- The entries are the layer's until the next collection; what the layer has not taken by then the collector takes
  itself, frees the blocks and sets the list's mark ("everything may have been freed": the layer forgets what it
  believes of the whole domain), so a block's memory is held from the collection that frees it to the next one at the
  most, whatever the layer does: a layer that does not take its lists cannot exhaust a device.
- The list holds 65 536 entries; a block freed beyond them is not listed, is free at once, and the mark is set. Domain
  0 keeps its thread caches; the others allocate under the allocator's lock.

`tests/native/domain_test.c` (`make check-native`, as it is, with `PA68_GC=poison`, `domain_test stress` with
`PA68_GC=stress`, and `domain_test review` plain and with `PA68_GC=poison`) drives the domains against libraries of
its own, whose memory is a memfd mapped twice: the view the collector hands out, which the test protects while the
collector runs (any byte the collector reads or writes there itself is a fault the test counts; the guard is shown to
count a byte read on purpose), and the view `fill` writes through.

- Its parts: the zero contract in four domains (72 sizes at the classes' edges, large blocks and blocks mapped by
  themselves, three rounds, in a library whose fresh memory is a pattern too); models of four domains side by side, 28
  rounds, every account exactly what its model holds; the allowance against the rule written a second time for twelve
  budgets and live sizes, the reserve and a request; whole arenas given back (and kept: the first, the one a block
  lies on; a block of two arenas' free runs lies in one; a refused arena asked once); the list of what is freed (and
  the blocks beyond a full list, free at once); a library that refuses; eight threads in three domains.
- Its collections take every library's list afterwards, as the layer does.
- Its `review` parts, in a process of their own (a process has 30 library domains), are what the review of X172a
  found: the sizes asked of a library that refuses large arenas from a first arena that is no power of two, and the
  largest arena; an arena refused back after the pattern; listed blocks put to no other use until the list is taken (a
  block of a class, one of its own) and what the next collection takes of them when the layer has not (blocks, an
  arena, a mapping of its own); a new budget and the poll's flag; refused mappings of their own taken again; the
  reserve of a block of its own; domain 1's account; a library whose `map` calls the collector (in a child); the
  causes in the report (in a child with `PA68_GC=verbose`).
- `plan/scratch/x172/defects_x172a.py` planted 54 defects in copies of the system layer (35 before the review, 16 that
  take a repair out again, 3 for the rule that the next collection takes what the layer left), each run against this
  test, X97's unit test, the older unit tests, the stress and workers runs of `tests/gc` and the cost bounds: every
  one is caught, all of them by this test (the lock left out, by a crash of the part with threads: a race).
- Its first run had six misses: two conditions of the collector that nothing can reach went (a free run of a library
  whose fresh memory is not zero taken as wholly used, which every free granule of it is already; the arena the tail
  is cut from kept, which is never wholly free), three were gaps of the test (the eight idle collections, the accounts
  between collections, domain 1's bytes in the heap's allowance), one an edit that did not build.
- The review's own harness (`build/validation/x172/review/work_a`: probes, two models, a judge of threads, its eight
  defects) passes on the repaired collector but for one probe that waits for a hang which is now the guard's message;
  its probes that never take the list of freed blocks were also run in a copy that takes it, as the layer does
  (`build/validation/x172/review_a/drain`).

What the heap costs now (`plan/scratch/x172/bench/table_a.py`, `build/validation/x172/table_a_a8.txt`: each program
compiled once by the build before, its object linked with the runtime of the build before and with the system layer of
either build, the least of nine runs of each taken in turns under the heavy lock, pinned):

| Program | Engine | Workers | Before | X172a |
|---|---|---|---|---|
| a row of 1 element made 2 000 000 times (`HEAP [1 : 1] REAL`) | native | 1 | 59.7 ms | 52.2 ms |
|  | C | 1 | 73.0 ms | 66.5 ms |
| a row of 16 elements, 2 000 000 times | native | 1 | 64.3 ms | 57.1 ms |
|  | C | 1 | 136.5 ms | 127.2 ms |
| a row of 1024 elements, 200 000 times | native | 1 | 26.3 ms | 26.1 ms |
|  | C | 1 | 452.5 ms | 449.8 ms |
| lists of 100 000 cells made and dropped 120 times, ten kept | native | 1 | 283.7 ms | 255.1 ms |
|  | C | 1 | 228.8 ms | 211.0 ms |
| a row of 8 elements an iteration of a `DPAR FOR` of 4 000 000 | native | 1 | 140.9 ms | 117.5 ms |
|  | native | 4 | 57.1 ms | 55.1 ms |
|  | native | 16 | 52.4 ms | 38.9 ms |
|  | native | 128 | 98.2 ms | 87.4 ms |
|  | C | 1 | 240.0 ms | 227.3 ms |

The entry itself (`build/validation/x172/mb/mb.c`: 20 million blocks of 48 bytes, the collections timed apart) takes
6.27 ns where it took 7.52 in one thread, 6.59 where it took 7.76 on the multi-threaded path (`mb/mbtable_a8.txt`).

- What the split first cost, and why the heap is faster now: (1) `hand_out` as a call of its own (half a nanosecond an
  allocation, at every placement of the library's text: `padtable.txt`): it is always in place.
- (2) The accessor `gc()` was one routine with the collector's making: every allocation saved six registers and set up
  the making's frame before it found the collector made (88 bytes in the base, 1592 with the domains: the
  multi-threaded entry 0.3 ns slower, the same at every placement of the text and of the collector's own tables,
  `padtable_m.txt`, `pretable.txt`); the accessor is in place now and the making a routine of its own, which the base
  did not have either.
- (3) Every allocation read the field `sites` (`PA68_GC=sites`), which in the base lay on the cache line of the heap's
  total, which every thread adds to at its refills: a parallel loop of small rows was a seventh slower for it at 16
  and 128 workers.
- The base with nothing changed but that flag read from a static of its own takes 39.2 ms at 16 workers where it took
  47.7, and 81.4 at 128 where it took 91.7 (`fstable.txt`); the flag is a static now.
- The collections are the same in both: their number, the live and allocated bytes at each, the elements walked and
  the words of data stacks read (`build/validation/x172/par_rows_verbose.txt`, the program at 1, 4, 16 and 128
  workers): the heap's rule of D44 is computed as before.
- The collection of a heap of two million blocks that point at each other (the review's `bench_mark.c`, eight
  placements of the text) takes 19.94 to 21.04 ms where the base takes 21.66 to 21.90, a ratio of 0.915 to 0.964 at
  the eight placements (`review_a/bench_a8/table.txt`).

Two costs that the cost hunt of 2026-11-29 found in the collector (`build/validation/costhunt/REPORT.md`, its #6 and
#7) went with X172a, measured on its tree.

- (6) The byte that every poll of every worker reads, `pa_gc_pending`, lay on the cache line of the allocator's lock,
  which every thread writes at every refill of its cache: every refill made the next poll of every other thread a
  miss.
- It, the lock, the read flags (`MULTI`, `SITES_ON`, `NDOMS`) and the collector's pointer each lie on 128 bytes of
  their own now (`Line`; the processors fetch lines in pairs).
- (7) The index of a block in its span was a division at every allocation and every marked word: a span of a class
  keeps a reciprocal, and the index is a multiplication and a shift, exact for every class and every offset below a
  granule (checked for all of them: `build/validation/x172/recip_proof.txt`); and the thread's cache is a `const`
  thread-local (no lazy state asked at every allocation).
- The processor time of allocating parallel loops (`plan/scratch/x172/bench/poll_table.sh`, the cost hunt's method:
  each program compiled once and linked with the system layer of the base, of X172a before the two and of X172a, at
  three placements, the least of five; the range over the placements):

| Program (a `DPAR FOR`) | Workers | Base | X172a before | X172a |
|---|---|---|---|---|
| 50 rows of 4 elements a body, 400 000 bodies | 4 | 0.709 to 0.741 s | 0.645 to 0.677 s | 0.614 to 0.636 s |
|  | 16 | 1.438 to 1.518 s | 1.129 to 1.153 s | 1.036 to 1.038 s |
|  | 64 | 2.515 to 2.573 s | 2.303 to 2.421 s | 2.115 to 2.174 s |
| a row of 8 elements a body, 4 000 000 bodies | 4 | 0.162 to 0.165 s | 0.142 to 0.147 s | 0.139 to 0.148 s |
|  | 16 | 0.288 to 0.317 s | 0.213 to 0.219 s | 0.205 to 0.209 s |
|  | 64 | 0.620 to 0.669 s | 0.425 to 0.442 s | 0.362 to 0.379 s |
| the same as the first with `LOC` rows (the polls alone) | 4 | 0.441 to 0.446 s | 0.417 to 0.435 s | 0.415 to 0.428 s |
|  | 16 | 0.455 to 0.461 s | 0.460 to 0.464 s | 0.462 to 0.467 s |
|  | 64 | 0.542 to 0.609 s | 0.541 to 0.568 s | 0.556 to 0.571 s |

The entry and the heap's programs above are measured with both. The time of such loops still grows with the workers: at
64 workers the 145 collections of the first loop take 177 ms of its 0.56 s (1.2 ms each, where they take 0.27 ms at 4
workers: every collection stops every worker and empties every cache), and 0.42 s of system time go to fresh pages (98
MiB of arenas mapped where 4 workers need 32 MiB: each worker's cache takes the rest of a span of every class it uses);
`build/validation/x172/poll_a8/verbose_workers.txt`. That is for the roadmap, not for this change.

### The threads of the collector (X229)

**In short.** Only a thread that takes part in the collections allocates from the collector, and where such a thread
ends its cache of free blocks goes back, so that no collection reads or writes the storage of a thread that has ended.

- **Who allocates.** A thread takes part in the collections where it stops wherever the world is stopped (a worker of
  the pool) or is the thread that collects. The thread that makes the collector (the program's main thread, `pa_init`,
  which also starts the workers) takes part, and so does every thread that calls `pa68_gc_thread_known` (the pool's
  workers, at the start of `worker_main`). Any other thread is refused where it first takes a cache, where it asks for
  a large block or for a block of another domain: the program ends with `pa68: error F-implementation: a thread the
  runtime does not know allocated from the collector ...` and status 70. Such a thread cannot take part: nothing stops
  it where the world stops, and a collection would run beside it over the lists it takes from. On the path of one
  thread (no worker has started) a thread the runtime does not know is not detected: nothing is asked there (a test of
  a byte of the thread-local at every allocation cost 0.2 to 0.7 ns of 12, below); it takes no cache, so its end
  leaves nothing behind, but it allocates beside the main thread without the lock. Only foreign code that names the
  runtime's internal entries can be such a thread, in the hosts that export them (below); the review of X229 saw the
  heap of the interactive engine corrupted that way. So can the main thread itself while a call marked `BLOCKING` has
  parked it (F6b-1): it takes part by thread, but a parked thread is not stopped where the world stops, and foreign
  code on it that names the collector's entries allocates beside a collection (a fault on the build before too). A
  thread that allocates after its cache was given back (a destructor of its thread-local storage that runs behind the
  collector's) is refused ("... after its end").
- **Which threads could.** Through the interfaces of PA/68 none that ends: the pool's workers and the helpers of calls
  marked `BLOCKING` (F6b-2) never end, and a helper runs the C function only; a device's thread runs bodies that
  allocate nothing (DEVSUBSET); a thread of a C library that calls back is served on the main thread (X215d;
  `spec/foreign_interface.md` 4.5, D120), and the part of the adapter that runs on it allocates nothing; the reference
  interpreter's threads for calls that are out run C alone. Foreign code reaches the collector only by naming its
  entries (`pa68_gc_alloc`, `pa68_gc_alloc_in`, the helpers of `rt/c/pa68rt.h`), which a program compiled natively or
  through C, or the reference interpreter, does not export to the libraries it loads (`tests/ffi/thread_allocates.a68`:
  the library finds none); the interactive engine and the interpreter an installation ships (`pa68i`, linked with
  `-rdynamic`) do. There a library's thread that allocates is refused where workers exist
  (`tests/ffi/thread_allocates_jit.a68`) and allocates beside the main thread where none has started (the roadmap);
  before X229 it allocated everywhere, and where it had taken a cache the sweeps behind its end wrote into its storage
  without a word.
- **The end of a thread.** A thread that becomes known sets the value of a key of the threads' library (made with the
  collector), whose destructor the C library runs in the first round where the thread ends: behind its routine, at
  `pthread_exit`, at a cancellation, never for the main thread at `exit`. (The review of X229 found the value set at
  the first refill too late: the C library runs the destructors in four rounds at most, and a thread whose first block
  was asked in the last round registered a cache no destructor saw.) The destructor (`cache_ends`) marks the thread
  ended; a thread that took no cache is done then, without the lock and without a wait. For one that registered a
  cache at a refill it takes the allocator's lock and waits behind a collection that runs (`pa68_gc_begin` and
  `pa68_gc_end` say so under the lock, and the end wakes those that wait): a thread that ends takes no part in the stop,
  it waits it out, as every wait does. Then the cache comes off the registry and what it holds goes back as a sweep
  gives it back: the blocks of its lists onto the class's free list, the rest of a range to its span, which is the
  next carved (nothing is written into those blocks: their pages stay as the system gave them); what was charged for
  them comes off the account, the bytes in use and those allocated since the last collection. A collection since the
  last refill would have emptied the cache, so the account holds what it gives back.
- **A fork.** The child has the forking thread alone. Handlers of `pthread_atfork` hold the allocator's lock across the
  fork (behind a collection that runs), and the child drops from its registry every cache but the forking thread's,
  without touching their storage (a copy in the child, or nothing), so its collections write into no other thread's
  storage and its lock is free.
- **What it costs.** Measured on 2026-12-19 alone on the machine (both heavy slots and the defects lock held;
  `build/validation/x229/timing`), against the build before (its runtime is main's), with a variant that asks a
  byte of the thread-local on the path of one thread as well, which was taken out by this table. The system layer alone
  (`plan/scratch/x229/bench/allocbench.c`: blocks of 16 to 191 bytes between collections; ns an allocation, the median
  over seven placements of the library of the least of three runs; one thread with no worker started, then 1 to 128
  threads with caches): 12.76 before, 12.29 now; 14.52, 14.81 at one thread with a cache; 15.19, 14.95 at two; 16.14,
  16.56 at four; 31.82, 31.83 at sixteen; 250.7, 251.0 at 128 (the build before moves by 2 to 11 % over the placements).
  The path of a small block under several threads is the instructions it was (the disassemblies compared with the
  registers masked); a large block asks the byte before the lock. The variant with the test on the path of one thread
  was 0.2 to 0.7 ns slower than the same code without it at all seven placements (1.4 to 5.7 %), and a loop that makes
  rows on the heap 5 to 8 %: that test went, and a thread the runtime does not know that allocates there is not refused
  (it takes no cache: the roadmap). Programs (`alloc_HEAP_16`, `par_rows` at 1 to 128 workers, `pollheap` at 4 to 128,
  the processor seconds, the least of five at three placements): one thread 0.0585 to 0.0607 before, 0.0558 to 0.0581
  now; `par_rows` within the placements' spread at 1, 16 and 128 workers, 2 to 7 % above at two and four (where the two
  builds of this table whose paths of several threads are the same instructions differ by up to 3 % at one placement);
  `pollheap` within it. A collection takes the allocator's lock twice; a thread pays one key operation at its first
  refill and the giving back at its end.
- **What checks it.** `tests/native/threadend_test.c` (`make check-native`, as it is, with `PA68_GC=poison` and with
  `PA68_GC=stress,poison`): refused threads in child processes (a cache, a large block, a block of domain 1, an
  allocation behind the thread's end, behind the end of a thread that took no cache, and a first block asked in the
  last round of the destructors; the path of one thread, which is not asked and leaves nothing registered; a thread
  that takes part as the control); ten threads that
  end between collections on stacks the test gives them, so that it fills the stack with a pattern behind the end and
  counts what the next collection writes there (nothing; 704 bytes, the cache's arrays, where the cache stayed
  registered), for five classes whose cache is a range (the next block of the class is the one behind the thread's
  last, no page behind it was written: `mincore`) and five whose cache is a list (the next blocks of the class are the
  dropped ones the thread did not use, every one); three threads that end while another collects, inside a sweep (the
  unmap of a library domain's block the sweep gives back) and beside the allocator's lock (a library's map), each not
  ended 200 ms later, and a thread that took no cache, which ends at once while a collection runs; the child of a
  fork, whose registry holds the forking thread's cache alone and whose collection writes nothing into the copy of
  another thread's storage, also where the fork came while another thread held the allocator's lock; 32 threads that
  end and start beside 300 collections, some of them behind a collection, with
  every block's pattern and the account checked at every collection. `tests/ffi/callbacks_threads_end.a68`: threads of
  a C library that call allocating routines back and end, beside workers that allocate, on the compiled engines at
  one, four and 128 workers and under the stress mode; `tests/tools/gc-check.py --thread-caches` reads the report of
  `PA68_GC=verbose` ("thread caches: N registered, 0 given back ..."): such threads take none.
  `plan/scratch/x229/defects_x229.py` plants 32 defects in copies of the system layer and of `rt/c/pa68par.c`, each
  judged by the unit test, the older unit tests, the threaded callbacks natively and `tests/gc` at four workers under
  the stress mode: 31 are caught, all but one by the unit test (a worker that does not say that it takes part is
  caught by the programs alone); the one missed asks the wait once where it is a loop, which only a wake-up that comes
  late or spuriously tells.

### Vector generators and the table of sites (X172b)

**In short.** Every `VEC` generator is a site with a record in its unit's table of sites (what it allocates, how many
dimensions, its bounds where constant), which the layer of devices reads to place its storage.

A vector generator (`VEC`, `spec/vec.md`) has a *site*, its number in its unit, and every unit with sites has a *table
of sites*, `pa_vecsites_U` (`plan/x172_design.md`, section 5): natively in `.data.rel.ro` beside the descriptors,
through C a `static const` array.

- A record (`pa_vecsite` in `rt/c/pa68vec.h`, 128 bytes, format 1) says where the generator stands, the bytes of an
  element of its outermost row (of the referent where it is no row) where those may lie in device storage, else 0 (a
  row of rows, a structure holding a row: their inner rows' elements may still lie there), the dimensions of its
  outermost row, the bounds that are denotations (also where the optimiser has carried one there; any other constant
  counts as unknown), and how many loops are around it in its routine (one more inside the body of a `DPAR FOR`).
- (X177a) Format 2 says what the program does with the storage: its *consumers* (a record `pa_vecuse` each, 32 bytes, in
  a table `pa_vecuses_U` beside the unit's table, the record pointing at its first: an offer of the library's whole-row
  work that takes the row lent, with the operation's code where it is a constant there, or the body of a `DPAR FOR` or
  of a `DPAR` unit that reads it in place; for each the loops of the generator's routine that hold it and the
  generator, and its loop depth), its *host writes* and *host reads* (0 none, 1 only before the first consumer, 2 after
  a consumer, -1 unknown) and its *escapes* (bits: 1 stored where it is lost from sight, 2 given to a routine whose text
  is not followed, 4 given to C, 8 yielded or made part of another value, 16 a use the pass does not know, 32 kept in a
  slot of the program or a module that code compiled apart may read: a later input of a session, or another object
  where the unit is compiled for linking). The runtime reads formats 1 to 3 and takes any
  other for no data.
- (V7a) Format 3, written where a consumer of a unit's sites is a body (of a `DPAR FOR`, or a unit of a `DPAR`), is
  format 2 and more: a body's consumer record says what `DEVSUBSET` decided of it (`what`: 1 eligible, 2 it needs
  binary64, 4 binary32, 8 and 16 its PTX and OpenCL C texts, which nothing writes yet; 0 where it is not eligible or
  where one place holds the bodies of several routines) and points at its profile (`op`, 1 up, 0 none), and the header
  gives the number of profiles and their place (`pa_vecprofile`, 32 bytes each, `pa_vecprofiles_U`; `doc/ir.md`). A
  unit whose table has no body keeps format 2, and nothing else of a program's text changes. The runtime reads format 3
  as format 2 and more: since V7b a consumer that is an eligible body counts as an offer where the device that places
  runs bodies (`pa_sched_bodies`).
- (V7b) With `--vec` (a list but `none`) the native emitter writes for every `DPAR FOR` whose body is eligible an entry
  in `.data.rel.ro` (`pa_vecbody`: format 1, the captures, the loop's node, the texts and their sizes (none before V7c
  and V7d), the formats, the result's kind and bytes, the record's bytes, the capture table, the profile, and
  `pa_vec_layer`, which brings the layer into the link), makes the result with `pa_x_vec_new_row_d` and calls
  `pa_x_dpar_for_dev (args, entry)`; a loop without one is emitted as before. The C emitter writes no entry (`doc/vec.md`,
  "The bodies of `DPAR FOR` loops").

The facts come from the pass `VECSITES` (`src/ir/vecsites.a68`), which both emitters (and so the compiled session) ask
on the IR after the optimiser, only where there is a site, and which `pa68ir --vec-sites` dumps (with `--module`, the
table of a packet compiled for linking; `tests/ir/vecsites*.a68` are its goldens: a consumer seen or missed shows in no
value). Every heap instruction of a site makes its storage (the optimiser's copies of a routine put in place, a bound of
a mode lowered at each of its applications), and the site's facts are the union of theirs, its loop depth the deepest.
From each it follows the name the generator yields as values: through a store into a slot (to every load of the slot,
in any routine), through a dereferencing that lends the row (X82, X83), through a slice or a selection, and into the
parameter of a routine whose text it knows (a closure, or a slot stored once with a closure, as the optimiser knows a
callee) by a summary of what that routine does with the parameter. A summary asked for while it is being made (a
recursion) yields what it holds so far, and what was made with it is made again until nothing grows (the facts only
grow, so a ring of routines reaches its fixpoint). Anything it does not know is an escape: the rule names what is fine.

Order is the control flow's: an access comes after a consumer where a way leads from the consumer to it that does not
pass the generator (which makes the block anew); the ways are the branches and jumps of the routine, and from every
instruction that may call compiled code to each label of the routine that a jump of another routine comes to. A call
keeps its own order: its summary says of each access whether it can follow a consumer within the call, and of each
consumer whether it comes round within the call (one loop more than the call's own). A consumer's loop depth counts the
loops of its routine (a loop a label, to the farthest branch back to it, the calls that a jump of another routine comes
back from included: every cycle of the control flow lies in such stretches) that hold it, and the number of them that
hold the generator too. Its position in the table is one the object holds (a consumer put in place from another unit's text in an
object compiled for linking has none: unknown). The pass is linear in the records of a site and the instructions of its
routine (`tests/tools/vecsitescost-check.py`). Two of its rules correct the concept
(`plan/vec/concept.md` 4.8; `plan/x177_design.md`, section 9):

- *Host reads are described beside host writes* (the record's former spare word): a read on the host of a page that
  lies on a device moves it home as a write does (P7: faults at 4.4 to 4.7 GB/s), so the scheduler's rule that sends a
  unit home behind a computation takes either.
- *A position is an instruction of the generator's routine*: an access inside a routine that the walk followed from a
  call stands at the call, and one reached through the static chain from another routine has none (its fields say
  "unknown" then, as the concept wants of a field that is not known). The host side of an offer is not counted: the
  library's fallback for the same computation, whose placement is the scheduler's (else every row a library routine
  offers in a loop would look read back and forth). It is the reads and bodies of a call of another unit whose summary
  holds the offer (a routine of the caller's own unit keeps them: they are the program's), and, where the optimiser has
  put the library's text in place, those in the part of its conditional that runs where the layer says no (behind a
  branch on the offer's yield or on `vec ready`). The reads and bodies of the library's other calls are counted.
- The header (record 0) gives the format, the number of sites and the name of the layer. Which parts of a value may
  lie in device storage is one rule for both emitters, `vec_plain` in `MODES` (a value with no name, row, routine,
  future or file in it; a row's elements by the rule of their mode).

A vector generator allocates where a heap generator does, with its site: natively a plain referent by `pa_x_vec_d` (the
descriptor, the count, the size, the record) where `HEAP` calls `pa_x_heap_d`, a row's elements by `pa_n_init_storage`
with the record in its fifth parameter (`where`: 0 the data stack, 1 the heap, otherwise a site; the emitter passes 0
and 1 as before, so the text of a `LOC` or `HEAP` generator does not change); through C the plain blocks of a vector
generator by `pa_x_vec_c` behind a test of `pa_vec_on`, written only in programs with sites. With nothing attached every
block of a vector generator goes to the heap: `pa_vec_on` is 0 until the layer (X172c) has a device ready, and is asked
before anything else.

Which objects a program links: the flag `pa_vec_on` is defined in the pool's object, which every program links on both
paths; the native helpers name `pa_x_vec_d` weakly; the layer's object (`pa68vec.o` in `libpa68rt.a`) defines
`pa_vec_layer`, which the header of every table of sites names. So the layer comes into a program only with a table of
sites, and a program that writes no `VEC` links nothing of it, natively and through C (where the flag lay beside the
layer, every native program linked the layer, and an object put before the runtime's text moves its code: x170 measured
8 % for 1.3 KB). `tests/tools/veclink-check.py` (in `make check-vec`) reads the executables with `nm`: a program without
`VEC` defines none of the layer's symbols, one with defines them all.

`make check-vec` runs the vector tests on the four engines (the native one with the optimiser too), reads the tables and
the calls of every site out of the native, the optimised native and the C text of `tests/vec/sites.a68` and of
`tests/vec/sites_mod.a68` (a module's unit and the program's, each with its table; `tests/tools/vecsites-check.py`,
against the `.sites` goldens beside them), and the link check above; `tests/gc/vec_rows.a68` (rows of every size class
made and dropped, in a loop and in a `DPAR FOR`, and one made in a routine that outlives it) runs in the stress line of
`make check-gc`. The texts of every other program are the same as before, byte for byte (the native text with and
without the optimiser and the C text of the 761 tests that write no `VEC` and of the compiler itself:
`plan/scratch/x172/texts_b.py`, `compiler_texts_b.sh`).

What a generator costs (`plan/scratch/x172/bench/table_b2.py`, `build/validation/x172/table_b3.txt`: a row of K reals
made in a loop; each program compiled by the build before and by this one, natively linked with 0, 16, 32 and 48 bytes
before its first text section, which moves its code and the runtime's behind it, through C once; the least of seven runs
in turns, pinned; measured on X172a before the cost hunt's two repairs, which change the heap's allocation of both sides
alike; `table_b4.txt`, the same on the final trees beside a run of planted defects, agrees within 2.5 %):

| Elements of the row (times) | Engine | `LOC` before / after | `HEAP` before / after | `VEC` (after) |
|---|---|---|---|---|
| 1 (2 000 000) | native | 32.6 / 32.7 ms (+0.5 %) | 54.5 / 54.6 ms (+0.2 %) | 55.2 ms (+1.1 % against `HEAP`) |
| 1 (2 000 000) | C | 16.0 / 15.9 ms (-0.3 %) | 68.8 / 69.2 ms (+0.6 %) | 68.9 ms (-0.5 % against `HEAP`) |
| 16 (2 000 000) | native | 33.1 / 32.9 ms (-0.4 %) | 57.5 / 57.9 ms (+0.8 %) | 58.4 ms (+0.7 % against `HEAP`) |
| 16 (2 000 000) | C | 16.2 / 16.4 ms (+1.3 %) | 123.6 / 123.6 ms (+0.0 %) | 124.8 ms (+1.0 % against `HEAP`) |
| 1024 (200 000) | native | 9.6 / 9.5 ms (-1.0 %) | 25.7 / 25.8 ms (+0.3 %) | 25.8 ms (-0.1 % against `HEAP`) |
| 1024 (200 000) | C | 8.1 / 8.2 ms (+0.7 %) | 490.2 / 484.1 ms (-1.2 %) | 495.8 ms (+2.4 % against `HEAP`) |
| 10^6 (300) | native | 22.1 / 21.6 ms (-2.2 %) | 10.4 / 10.2 ms (-1.4 %) | 10.4 ms (+2.0 % against `HEAP`) |
| 10^6 (300) | C | 22.1 / 22.1 ms (-0.1 %) | 32.9 / 33.2 ms (+0.7 %) | 33.1 ms (-0.1 % against `HEAP`) |

The one difference a vector generator makes with nothing attached is the test of `pa_vec_on` in `pa_n_init_at`, natively
a load and a branch for every row.


## Part 4: The processor: its level, its vector units, the optimiser

### WP X: the optimiser and the native code (slices X1 to X3)

**In short.** `--opt` rewrites the IR before every engine (`src/ir/opt.a68`), and the emitter keeps values in
registers, fuses loads and stores and reads through base registers (`plan/x_design.md`).

Milestone E (Foundation §11.5, `plan/x_design.md`) starts from measurements: the natively built
`pa68c` compiled `src/driver/pa68skel.a68` with the 28 modules in 17 s against 5.5 s for the C
backend's build and 2.5 s for ga68's; a gdb sampling profile put the time in the emitted code itself
(the parser's `prio_of`, the mode table's `resolve`/`canonical`/`intern_row`), not in the runtime or
the collector. Two layers answer it.

**The IR optimiser** (`src/ir/opt.a68`, module `OPT`, `pa68c --opt`, `pa68run --opt`, `pa68ir --opt`) rewrites the
typed IR before any engine sees it and leaves the operation set unchanged, so the reference interpreter, the C backend
and the native backend all run the optimised program and the differential with `--variant=--opt` (`make
check-opt-corpus`) checks the rewrites against all three at once; `verify` runs over the result (`make check-opt`,
`tests/opt/*.ir` goldens of optimised dumps).

- Per routine: basic blocks and dominators; slots a nested routine stores into are *captured*, every other slot is
  private to its activation; loads are forwarded within a block (store-to-load and load-to-load) and a private slot
  with a single store whose block dominates the load is promoted to the stored value, except in routines a nonlocal
  `jump` enters (the C backend keeps values in C locals across the `longjmp`); unused pure values (`const`, `ld`,
  coercions, loop arithmetic, comparisons of plain values) and stores to slots no load reaches are deleted to a
  fixpoint, which also drops the standard prelude's unused declarations (the unit of a small program shrinks from 3443
  to 440 instructions); `enter`/`leave` pairs whose own body contains no `loc`, `closure` or task start are elided and
  the labels' depths recomputed; a `brfalse` of a conjunction of pure conditions (comparisons, boolean connectives,
  field selections) becomes one `brfalse` per condition, so a condition ladder stops at its first false member; a
  compaction renumbers the instructions and remaps every operand through one visitor over the operand shape of each
  operation (`remap_operands` of the `IR` module, shared with the emitter and the verifier).
- Value lists in the extra row are unshared first (several generators of one declaration share their bound list). The
  pass costs nothing measurable on the compiler's own sources and shrinks the C text by 10 %.

**The native code** (slices X2 and X3, `AMDSYSV`): integral `+ - *`, `OVER`, `MOD`, monadic `-` and
`ABS` of up to 64 bits are inline (`jo` to a failure only under the overflow check, otherwise
wrap-around; shorter sizes sign extend and, under the check, prove the fit as `pa_fit_i` does, and so does an
integral `SHORTEN` (from 128 bits the high word against the sign of the low one: X181);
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
only the cells in which a value lies that the frame map names ("What a prologue clears" above).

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
and the inliner's budget, depth and growth bound.

- `pa68c --cpu=NAME` selects a record (`generic`, `zen5`), `--tune=ITEM,...` changes single facts (`prefetch`,
  `no-prefetch`, `prefetch=HINT`, `distance=N`, `latency=N`, `loop-align=N`, `inline-budget=N`, `inline-depth=N`,
  `inline-growth=N`). The emitter aligns loop heads, emits the prefetch hint at the element latency-over-body-length
  iterations ahead when the hint is on, and prefers 32-bit immediates.
- `tests/tools/ab-check.py` (`make ab`) measures one program under several settings; `pa68tune` (`make tune`,
  `TUNE_BIG=1` adds the compiler itself) measures the knobs in on the machine at hand over the workloads of
  `tests/tune` and writes `build/stage0/cpu.tune`, which `pa68nc` and `pa68cc` prepend to every compile. On the
  development machine the compiler is fastest with a budget of 40 and bounded growth (`plan/x_design.md` has the
  tables); prefetch hints lose on every sequential workload tried.
- An integral or boolean result whose only use is the instruction that follows stays in `rax` (X8; measured without
  effect on time, kept for the smaller code). The text is produced in one chunk per routine (local labels carry the
  routine's number) and a tail, joined in routine order (X9).
- The chunk of a routine is the value of a `PURE PROC` (`emit_chunk`) run by a deterministic loop, `[] RoutineText
  chunks = DPAR FOR r TO nr DO emit_chunk (r) OD`: its free dependencies are the unit's rows, the prepass rows as
  values and the mode facts as rows (canonical index, kind, size, alignment, flatness, scope, classification, field
  offsets, deflexed and payload modes), computed once after the mode table is closed; the table itself is read before
  the loop only.
- The runtime runs the bodies in parallel once it has workers (R0); the neutraliser runs the loop serially under ga68.
- The optimiser's inliner (X5, `doc/ir.md`) removes the activations of the small routines the compiler calls millions
  of times (`cm`, `canonical`, `kind`): 8.8 → 8.1 s. The collector's allowance between collections is two live heaps
  (`PA68_GC=growth=N`, `doc/cabi.md`): 35 collections instead of 69 over a compiler run, 7.9 s. The stage-1 builds
  take the optimised IR (`PA68_OPT`, `--opt` by default).
- Every operand text of a line is given to `line` as a display of pieces, `line (("        movq ", val (a), ",
  %rax"))`, which `emit` appends in place: no concatenation per line (X11; one native emission of the interpreter
  allocated 7.5 million short strings before).
- The address of the emitter is formed by `val`/`addr`, which know the indirect values; a hand-formed `value_off + k`
  once read the high eightbyte of a 128-bit field past the frame instead of the base register.
- One sum of that kind is the emitter's own: a selection from a structure value has no storage where it can lie inside
  its operand's (`fused_sel`), and its place is the operand's place plus the field's offset.
- That holds only for an operand with a place in the frame: a selection from a field that is itself read through a
  base copies its field out (X73; until then the field of a field of an element of a row value read the frame at the
  field's offset).
- The harness scripts `pa68nc` and `pa68cc` run the compiler through `$PA68_TOOL_WRAP` when it is set (a backtrace or
  memory-checker wrapper for whole harness runs). Next: the same fusion for slices of row values, register homes for
  scalars, the collector's thresholds.

Zeroing a register by `xor` instead of a move of 0 makes the native text 0.8 to 1.5 % smaller and nothing faster on
this machine (Zen 5; `build/validation/xorz/`). It is to be folded into a change that touches those handlers anyway,
with a check that no zeroing `xor` stands between a writer of the flags and their reader (the `movl $0, %ecx` before
a `cmovl` in the row words).

### The processor level of a build (X170b, D105)

**In short.** A build is made for one level (`PA68_MARCH`: x86-64-v4 by default and for the packages, x86-64-v3 or the
baseline on request); every program starts with a check that refuses an older processor (status 70), and `make
check-level` scans every object for instructions beyond the level.

A build is made for one processor level, the Makefile's `PA68_MARCH`: `x86-64-v4` by default and for every release
package (D105's second addendum), `x86-64-v3` or `x86-64` (the baseline) for a bootstrap on an older processor; any
other value stops `make`.

- The level is appended as `-march=$(PA68_MARCH) -mtune=generic` to `GA68FLAGS` (the tools of the bootstrap stage) and
  to `PA68_CFLAGS` (the C objects of the runtime and of the tools, the test libraries, and the programs of the C path,
  which the wrappers compile with those flags) whatever they are given; the Rust system layer is built with `-C
  target-cpu=$(PA68_MARCH)` (its standard library stays as shipped, for the baseline); and `$(O)/share/pa68/level`
  holds it, one line (`x86-64-v4`, `x86-64-v3` or `x86-64`), installed beside the preludes, for the tools (the native
  emitter's default level).
- Before X170b nothing named a level: the C objects took the C compiler's default, which on this machine (Ubuntu
  26.04's GCC 15) is x86-64-v3, so the packages of 0.1.0 to 0.3.0 needed an AVX2 processor without saying so
  (`libpa68rt.a` held about 7 000 AVX and BMI instructions, `pa68i` about 7 100), and the C path's programs took
  whatever the user's C compiler defaults to; now they take the build's level.
- A build directory made again with another level makes its objects again: the runtime's by `$(RT)/flags`, the Rust
  layer and the test library by the same file, the stage-0 objects by `$(S0)/flags`.

**The start check** (`rt/c/pa68start.c`). Every program the build makes (the stage-0 programs, the stage-1 tools)
and every program PA/68 compiles (linked by `pa68nc` and `pa68cc`, from `lib/pa68/pa68start.o` in an installation)
holds an object compiled for the baseline whatever the level. Its constructor (priority 101, the first a program may
take; before it run only the loader, the C library and the argument capture of Rust's standard library, all compiled
for the baseline or the system's) asks the processor's level and, below the build's, writes one line and ends with
status 70:

```
pa68: error F-implementation: this PA/68 was built for x86-64-v4 (AVX-512 F, BW, CD, DQ and VL, and the system's state of their registers); this processor is at x86-64-v3
```

70 is the status of the failures of class implementation: the program is right and this implementation cannot run it
here (a usage error is 2, a refused program 3, a failure of the program 1).

- It writes through `write` and ends through `_exit`: before `main` nothing of the C library's buffered output is
  ready, and nothing of the program may run. Its floor is the build's level (3 for x86-64-v4, 2 for x86-64-v3; 0 for
  the baseline, where it passes every processor).
- The decision of the level is `rt/c/pa68isa.h`, which `pa68platform.c` (`pa_x_isa_level`, X170a) and the start check
  take in under names of their own, so that the start check is the one object compiled for the baseline.
- `PA68_ISA` below the build's level takes the processor for an older one, and the check fires on any machine: that is
  its test (`tests/tools/floor-check.py`: every program of the bootstrap stage, a program compiled natively and one
  through C, under each value: the status, nothing on the standard output, the line on the standard error).
- The object stands last on the link line: placed in front of the runtime it moved every function of the runtime by
  its 1352 bytes, and a program that writes 300 000 reals took 8 % (0.95 s and 1.03 s, the same within 1 % with the
  object at the end of the line) longer through C for that alone; an object is linked whole wherever it stands, and
  the constructor's priority, not its place, makes it run first.

**What checks the level** is a scan of the instructions, not a run: a program run on this machine says nothing of an
older processor.

- `tests/tools/baseline-check.py` (in `make check-level`) reads every function of every object, archive and program of
  the build, of an installation made from it and of a program compiled natively and through C, by the bytes of each
  instruction: a VEX prefix is x86-64-v3 (but the VEX forms of AVX-512's mask registers are x86-64-v4), an EVEX prefix
  x86-64-v4; the SSE3 to SSE4.2 forms, POPCNT, CMPXCHG16B and LAHF are x86-64-v2, LZCNT, MOVBE, BMI1 and BMI2
  x86-64-v3 (TZCNT, which an older processor runs as BSF, is none); FMA4, SSE4a, XOP, AES, PCLMULQDQ, SHA, ADX, RDRAND
  and the AVX-512 extensions beyond F, BW, CD, DQ and VL belong to no level.
- A function beyond the build's level is a failure unless a rule of the Makefile's `BASELINE_RULES` names it (XGETBV
  and the XSAVE family are x86-64-v3's, the system's word OSXSAVE, and count for nothing in the functions that test
  the processor with `cpuid` before they ask: the start check, `pa_isa_fill`, Rust's `_xgetbv`; `--guard`), each with
  its reason: the start check is held to the baseline in every build; Rust's standard library, shipped for the
  baseline, chooses some forms by `cpuid` at run time (AMD's FMA4 forms of `fma` and `fmaf` in `compiler_builtins`, in
  every build; in a baseline build also `memchr`'s AVX2 searches and the FMA3 forms of `fma`).
- The functions of the C toolchains' own static libraries (`libgcc.a`, the start files) that a linked program holds
  are counted apart: they are the system's, made for the system's level.
- On this machine they are x86-64-v3, as the C library is, so a baseline build made here still needs such a processor;
  made on a baseline system it links that system's. `make check-baseline` makes a build of the tree for each lower
  level beside the build, side by side, in `$(O)/x86-64-v3` and `$(O)/x86-64`, and runs its `check-level` (about two
  minutes for both side by side, most of it the builds); the nightly matrix checks both builds whole
  (`x86-64-v3-build`, `-scan`, `-check` and the same for `x86-64`: each build about a minute and a half, its
  check-level half a minute, its whole check about fourteen minutes (the baseline build's: 826 s), so about half an
  hour for both).

What the level changes, measured on this machine (Zen 5; load about 7 from other work beside it). The runtime's C
objects were x86-64-v3 before X170b (the C compiler's default), its Rust layer and the tools of the bootstrap stage
baseline code; the table puts the build before X170b beside the same tree built at each level. Milliseconds, the least
of five rounds taken in turns and of three copies of every program linked with 0, 256 and 2112 bytes of code in front of
the runtime (where the runtime's functions lie, apart from what they are), pinned to one processor
(`plan/scratch/x170/bench/base/table_v4.py`); natively (n) and through C (c); `gc` lists of 100 000 cells made and
walked a hundred times, `churn` `tests/gc/churn.a68`, `strings` a million strings made and joined, `transput` 300 000
lines of `fixed`, `whole` and `float`, `start` a program that prints a line; then the tools of the bootstrap stage: the
compiler on a program of one line and on its own sources, the reference interpreter on a loop of three million turns:

| program | before | x86-64-v4 | x86-64-v3 | baseline | v4 / before | v3 / v4 | baseline / v4 |
|---|---|---|---|---|---|---|---|
| gc, n | 207.0 | 209.2 | 207.0 | 211.3 | 1.010 | 0.990 | 1.010 |
| gc, c | 254.6 | 258.7 | 254.9 | 257.3 | 1.016 | 0.985 | 0.995 |
| churn, n | 259.8 | 259.8 | 256.5 | 256.7 | 1.000 | 0.987 | 0.988 |
| churn, c | 932.0 | 932.9 | 929.5 | 923.5 | 1.001 | 0.996 | 0.990 |
| strings, n | 266.0 | 233.9 | 262.4 | 256.5 | 0.879 | 1.122 | 1.096 |
| strings, c | 459.5 | 416.8 | 458.8 | 455.9 | 0.907 | 1.101 | 1.094 |
| transput, n | 701.1 | 642.2 | 744.7 | 689.7 | 0.916 | 1.160 | 1.074 |
| transput, c | 956.1 | 880.5 | 963.2 | 973.2 | 0.921 | 1.094 | 1.105 |
| start, n | 0.71 | 0.71 | 0.70 | 0.72 | 0.998 | 0.982 | 1.021 |
| start, c | 0.66 | 0.64 | 0.66 | 0.63 | 0.981 | 1.025 | 0.975 |
| the compiler on one line, n | 319.7 | 324.9 | 318.1 | 316.4 | 1.016 | 0.979 | 0.974 |
| the compiler on one line, c | 236.5 | 245.9 | 243.7 | 236.4 | 1.040 | 0.991 | 0.961 |
| the compiler on itself, n | 5950 | 6023 | 5940 | 6028 | 1.012 | 0.986 | 1.001 |
| the interpreter on a loop | 1110.7 | 1094.8 | 1091.3 | 1107.4 | 0.986 | 0.997 | 1.012 |

At x86-64-v4 the programs that make strings and write numbers run 8 to 12 % faster than before X170b, and 9 to 16 %
faster than at x86-64-v3 and 7 to 11 % faster than at the baseline, natively and through C; the collector's programs
and starts move by 3 % or less at any level, within the spread of such tables here (earlier tables of the same builds
an hour apart differed by up to 4 %). The tools of the bootstrap stage at x86-64-v4 took 2 to 4 % longer for a program
of one line and 1 % longer for the compiler's own sources than the build before, and the lower builds' tools were up
to 4 % faster than the x86-64-v4 build's (ga68's code at the level): that much is not told apart from the spread here.

### The C at -O2, and the blanks of a new row (X170d)

**In short.** The C the build compiles is at `-O2`; a new row whose elements hold no rows is made by building its
first element and copying it over the rest.

The C that the build compiles is optimised at `-O2` (`PA68_CFLAGS`, and through it `PA68_RT_CFLAGS`): the runtime's
objects, the C objects of the stage-0 tools, the generated runtime core and the programs of the C path. It was
`-O1` until X170d. The flags that fix what the text means stay as they were (`-fno-strict-aliasing`, `-fwrapv`,
`-ffp-contract=off`, no built-in elementary functions): the level changes what the C compiler does with the text,
not what the text means. `tests/tools/optlevel-check.py` (in `check-native`) reads the level from the debugging
information of every unit the C compiler made (`DW_AT_producer`, whose last `-O` option is the one in force).

The native backend's generator of a row (`pa_n_init_at` in `rt/c/pa68native.c`) gives every character of the
elements a blank (D16). It did that with a call of itself for every element, also for a row of characters: a call
a character. An element without rows inside takes no bounds, and its generator only blanks its characters into
storage that came as zeros (the data stack's two allocators, the heap's and, since X172, the VEC layer's all clear:
the collector's domains clear what they hand out, in shared memory by the library's fill), so every element is the
same: the first is made and the rest are copied from it in doubling runs. An element with rows inside takes its
bounds from the slots and gets a row of its own, so such elements are still made one by one. The C path has its own
loops (`emit_init_storage`) and was not slow there.

What the two cost and save, measured on 70eed9c and its variants (the cost hunt's way: the runtime's objects made
again with each change, the programs linked with each, three placements of the code, pinned, the least of five
runs, outputs compared; `plan/scratch/x170d/bench/`):

| what | base (s) | -O2 | the copy | both (X170d) |
|---|---|---|---|---|
| a row of 4096 characters made 50 000 times, natively | 0.299 | +7 % (+7 .. +7) | -97 % (-97 .. -97) | -97 % (-97 .. -97) |
| rows of 4096 structures with characters made 20 000 times, natively | 1.246 | -10 % (-11 .. -9) | -98 % (-98 .. -98) | -98 % (-98 .. -98) |
| 200 000 lines printed (whole, fixed), natively | 0.369 | -6 % (-7 .. -5) | -1 % (-1 .. -1) | -6 % (-7 .. -5) |
| the characters through C | 0.045 | +0 % (+0 .. +0) |  | +0 % (+0 .. +0) |
| the structures through C | 0.061 | -26 % (-27 .. -25) |  | -27 % (-29 .. -26) |
| the lines printed through C | 0.451 | -22 % (-22 .. -22) |  | -22 % (-22 .. -22) |
| the stage-1 compiler on a line, natively | 0.695 | -3 % (-3 .. -3) | -4 % (-4 .. -3) | -7 % (-8 .. -7) |
| the stage-1 compiler on itself, natively | 11.403 | -2 % (-2 .. -2) |  | -7 % (-8 .. -7) |
| the stage-1 interpreter: calls | 2.344 | -1 % (-2 .. -1) |  | -1 % (-2 .. -0) |
| the stage-1 interpreter: strings | 1.613 | -1 % (-2 .. -0) |  | -1 % (-1 .. +1) |
| the stage-1 interpreter: transput | 1.360 | -1 % (-2 .. -1) |  | -1 % (-2 .. -1) |

What the level costs is the C compiler's time and the size of what it writes, at every compilation of the C path: the C
of a one-line program takes 1.54 s where it took 1.06 (+45 %) and its object grows from 1.64 MB to 1.88 MB, the C of the
compiler itself (as stage1-c makes it) 163 s where it took 127 (+29 %) and 105.9 MB where it was 84.5 (pinned, the least
of three runs, the compiler's one run; a defects run of three builds at a time ran beside part of it). The copy makes a
native generator of a row of characters or of structures without rows inside as dear as clearing it twice
(blankcost-check.py: a row of 4096 characters 1.35 times a row of 4096 integers, which is only cleared, and 51 times
before; structures of a number and a character 4.9 times, 169 times before). -O2 alone made the old recursion 7 %
slower; the cost hunt's loop for rows of characters (9.6 times a row of integers) did nothing for structures.

### The upper halves of the vector registers (X87)

**In short.** Legacy SSE behind code that left the upper halves of the vector registers in use waits for their old
values; every C object linked with native text is compiled to clear them (`-mvzeroupper`,
`tests/tools/upper-check.py`).

The text the emitter writes for reals is legacy SSE (`movsd`, `addsd`, `sqrtsd`).

- Such an instruction writes the lower half of a vector register and keeps the upper one, and where the processor does
  not know the upper half to be clear the instruction waits for the register's old value.
- A C compiler whose default is AVX (`-march=x86-64-v3` on some systems; the one this was found on does not clear the
  registers by default either) copies and clears structures through the wide registers and leaves their upper halves
  in use when the function returns.
- The runtime was compiled so: the pool's `run_task` saves and restores a task's jump buffer through `%ymm0`, and of
  the functions of `libpa68rt.a` 289 used a wide register and none cleared it.
- Behind the end of the first task every real operation of the program waited, and a floating-point loop ran by the
  latencies of its instructions: a routine with a loop over `sqrt`, called 400 000 times, took 0.32 s at the outer
  level and 1.45 s inside the units of `DPAR`s nested five deep, and at 16 workers the same factor was missing from
  the gain.
- The upper halves stay in use until something clears them, and the system does when it takes the processor away: the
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

### Packed loops: maps (X171)

**In short.** A `FOR` loop whose turns are independent gets a fast path that does several turns at once (SSE2, AVX2 or
AVX-512 by `--cpu`, 256 bits at x86-64-v4 and 512 for `zen5`, D106), with the scalar loop's values, failures and
elements written.

A *map* is a `FOR` loop whose turns are independent: every turn computes from elements of rows at its control, from
values that do not change in the loop and from the control itself, and stores into elements of rows at its control.
The native emitter writes such a loop with a fast path in front of the scalar loop as it was. The fast path does
several turns at once in packed instructions, and leaves the loop to the scalar loop wherever it cannot go on. The C
backend and the reference interpreter do not change (the C compiler vectorises what it can, with `-ffp-contract=off`
and no `-ffast-math`).

**What a map is** is decided by `map_classes` in `src/ir/opt.a68`. The routine reads the IR of every routine, with
and without `--opt`, and does not depend on the processor; the comment above it gives the whole rule.
- The loop has the lowering's shape, and its step is 1 (a constant, or a value the fast path tests).
- The body has no branch, call, slot store or generator.
- Every row the body subscripts is invariant in the loop and holds `INT` or `REAL`. The control is its last subscript;
  the others are invariant. A row whose stride along it the mode decides and is not the element's size makes no map:
  a field of a row of structures, the column of a matrix (a trim whose last indexer is a subscript), a trim of one of
  those, or an identity given one of those (`strided`).
- A name the body reads that is not an element of such a row is a row's or a name's, or a variable's (a slot given
  only generated names of plain values).
- The operations have packed forms that give the scalar bits: `+ - * /`, monadic `- ABS +` of `REAL`, `+ -` and monadic
  `-` of `INT`, the assigning forms of these. An integral operand of a real operation is invariant.
- At least one store.

So a reduction (what it adds to is a slot) is no map, and nor is a loop with a neighbour (`x[i - 1]`), a call, a
choice, a `WHILE` part, a product of integers, or the control used as a real.

**How it is written.** `src/backend/amdmaps.a68` (module `AMDMAPS`) writes the fast path from what `emit_map_loop` in
`amdsysv.a68` hands it. The loop is handed over as steps (its instructions) and leaves (where each value from before
the loop lies: a place of the frame, a home register, behind a base, through the static chain, a constant). There is
one text for every level:
- SSE2: two lanes of binary64, the x86-64 baseline;
- AVX2: four lanes, VEX forms, x86-64-v3;
- AVX-512: eight lanes, EVEX forms and mask registers, for a processor of x86-64-v4 whose record says 512 bits
  (`zen5`).

The entry tests, once:
- the step 1 (a step written as a variable is compared at run time);
- whether there is a turn (none: the loop's end at once, for the price of one compare);
- the number of turns (one that overflows: the scalar loop);
- every row's stride along the control is the element's size;
- the loop's range and the other subscripts lie within the bounds;
- no row's name is NIL.

If any test fails, the scalar loop runs and fails where it fails. Two rows of which one is stored, whose elements lie
closer than a chunk (and are not the same), take the narrow form. An element the turn has stored and reads again under
the same row and the same subscripts takes the stored value in the chunk (no other turn's element is involved);
another slice that may be the same row, read behind the store, takes the scalar loop when the rows are the same at run
time.

A variable the loop reads once for all its turns (a name dereferenced as an invariant) may be one a stored row holds as
well: its name rowed (`REF [] REAL r = k`) in this compilation, in a module, in a module compiled apart or in an earlier
input of a session, so no analysis of one compilation can rule it out. The entry compares the variable's place with
the elements the turns store, and where it lies among them the scalar loop runs, which reads the variable anew at every
turn (`tests/simd/rowed.a68`, `fail_map_rowed.a68`, `tests/mod/maps_rowed.a68`, `tests/repl/maps_rowed.in`,
`tests/sep/maps_rowed`).

A chunk computes every value of its turns first and tests them: the real check (a result that is no finite number,
which a zero divisor gives too), and the integral overflow under its check. It stores only when no lane fails. A chunk
that fails leaves the loop to the scalar loop at its first turn, so the elements written and the failure are the
scalar loop's. A session can tell: `tests/repl/maps.in` looks at the rows behind failing maps.

The wide form takes chunks while as many turns are left as it has lanes. AVX-512 takes one chunk of 256 bits more when
four or more are left. The rest, and a loop with fewer turns than lanes, go one turn a step in scalar forms (VEX from
v3 on), without a test of the distances and without a wide register touched where none was.

Every step polls the collector. A pending collection stores the control, clears the upper halves and calls the
collector, and the path is entered afresh behind it. A poll that has called the collector at the same turn already
(the control in a word of the routine's scratch area) lets a chunk run first: the pool holds the collector's flag up
while a cancellation is outstanding, and a poll that called the collector at every look did no turn for as long
(`tests/ffi/fail_maps_stall.a68`; the scalar loop, too, does a turn between two polls). Every way out of code of 256 or 512 bits clears the upper halves
(X87).

The fast path writes `%rax`, `%rcx`, `%rdx`, `%rsi`, `%rdi`, `%r8` to `%r11`, the control's slot and vector registers 0
to 14. It writes no place of the frame, so the frame maps, the places values share (X129) and the prologue's clearing
(X95) do not change. No fused multiply-add is formed and nothing is reassociated: a lane computes what a turn computes,
with the instruction the scalar code uses and its operands in the same order (P6: the same bits in every width; a NaN
carries the first operand's payload as in the scalar code). The writer's limits are eleven vector values and five rows
(the analysis keeps to them); a map beyond them is written as before, with a comment that says why.

**The levels.** The processor records of `src/backend/targets.a68` carry the level (`isa`, the numbers of
`pa_x_isa_level`), the width a map uses (`vector_bits`), the threshold of the wide form (`pack_from`, the lanes) and
the build's level (`floor`):

| `--cpu` | level | packed maps |
|---|---|---|
| `generic` (the default) | the build's (`share/pa68/level`, written from `PA68_MARCH`; x86-64-v4 where the file is missing) | AVX2's forms at x86-64-v4 and v3, SSE2 at the baseline |
| `x86-64` | x86-64 | SSE2 |
| `x86-64-v3` | x86-64-v3 | AVX2 |
| `x86-64-v4`, `generic-v4` | x86-64-v4 at 256 bits | AVX2's forms |
| `zen5` | x86-64-v4 at 512 bits | AVX-512 |

The width at x86-64-v4 is a fact of the processor, not of the level: 256 bits by default (safe on processors that split
512-bit operations or lower their clock for them, which this machine cannot measure), 512 for `zen5`. A compilation for
a level above the build's (in a build of x86-64-v3 or of the baseline) puts an entry into `.init_array`. The entry runs before any compiled
routine and asks `pa_x_isa_level`. Below the level it writes, for example, `pa68: error F-implementation: the program
was compiled for x86-64-v4 and the processor has x86-64-v3` and ends with status 70. The build's own floor is checked
by `rt/c/pa68start.c`, first in every program and tool. A session writes the build's level. The levels judge what the
native emitter writes (`levels-check.py` reads its texts): a build for the baseline made on a machine whose own
toolchain is built for x86-64-v3 (Ubuntu 26.04's `libgcc.a` holds AVX code in ordinary functions, the 128-bit division
routines among them) still links v3 code from those static helpers.

**What it gains** (`plan/scratch/x171/costtable_x171.py`, under the heavy lock, one processor, the least of five,
nanoseconds a turn of `y[i] := a * x[i] + b`, 2e7 turns a program, the local rows; rows on the heap and trimmed 8 or 16
bytes off lie up to 84 % from them in AVX2 and 98 % in AVX-512 (at four turns), 113 % in SSE2 (at 64), and 23 % before,
one way in one table and the other way in the next: where the rows lie, not the form; no form is slower than the build
before at any length or kind of row, the least ratio 1.35):

| turns | before | SSE2 | AVX2 | AVX-512 |
|---|---|---|---|---|
| 1 | 3.87 | 2.78 | 2.80 | 2.88 |
| 2 | 3.54 | 1.45 | 1.58 | 1.58 |
| 4 | 3.88 | 0.86 | 1.22 | 0.90 |
| 8 | 3.23 | 0.57 | 0.43 | 0.40 |
| 16 | 3.79 | 0.46 | 0.30 | 0.25 |
| 64 | 3.25 | 0.33 | 0.15 | 0.11 |
| 1024 | 3.40 | 0.33 | 0.14 | 0.09 |
| 102400 | 3.18 | 0.30 | 0.13 | 0.11 |

Most of the gain is the form of the loop: the entry tests once, the values in registers, one test a chunk; the same
loop one turn a step takes 0.78 to 1.27 ns by its forms and where its code lies (`plan/scratch/x171/meas2.log`; a
program's time moves by a quarter with its text shifted by 48 bytes: `build/validation/x171/place_b`). Variables the
loop reads once (names, the rows `vars` of the table: `REAL a := 1.5, b := 0.25`) add the entry's tests against the
stored row: 3.01 ns at one turn in AVX2 where identities take 2.80, 4.36 and 3.87 before.
Sixteen bodies of a parallel loop over 1024 elements each take 0.83 ns a turn before and 0.037 with AVX2 at 16
workers.

**The checks** are `make check-maps`:
- `tests/tools/packs-check.py`: which loops of `tests/simd/maps.a68` are packed and in which form, at every level, with
  and without the optimiser; every loop of a packed form polls and clears the upper halves where it must.
- `tests/tools/levels-check.py`: the instructions a level's texts hold, over `tests/simd` and `tests/run`.
- The programs of `tests/simd` on every engine and at every level: the expected output of `maps.a68` is worked out by
  `tests/simd/maps.py`; `maps_par.a68` runs the maps of a parallel loop under the collector's stress mode at 1, 4 and
  128 workers.
- The start check under `PA68_ISA`, and the level read from a build's `share/pa68/level`.
- `tests/tools/mapcost-check.py`: the ratio to the scalar twin at 1024 elements and at one.

`tests/tools/a68gen.py` writes maps behind its loops over a row (a cascade among them).

**Not yet:**
- other element modes (`SHORT REAL`, `BITS`, `BOOL`, `CHAR`);
- subscripts at the control plus a constant;
- the control as a real;
- products of integers below v4;
- choices in the body (blends);
- unrolling (measured not to be needed for the turns to overlap);
- the chunk of 256 bits of AVX-512 for four to seven turns: it is taken only behind a chunk of 512, so such a loop
  goes one turn a step (1.22 ns at four turns where AVX2 takes 0.86);
- the scalar arithmetic of the rest of the code in VEX forms, and `REAL` values in registers, the real check by masks,
  wider stores (X171b to X171e, each when its table pays).

`map_classes` counts the integral constants of a loop's subscripts against the writer's eleven vector values, so a map
with many of them is missed.

### REAL homes (X171c)

**In short.** With `--opt`, a `REAL` variable no other routine reaches lives in a vector register where its uses
outweigh the calls around it; the real division is written in place.

A binary64 variable of a routine that no other routine reaches (no nested routine, no body of a task, no later input
of a session: `outside_slot` in `amdsysv.a68`) lives in a vector register for the routine's whole text: `%xmm16` to
`%xmm31` at x86-64-v4, `%xmm8` to `%xmm14` below (`%xmm0` to `%xmm6` are the emitter's scratch, `%xmm7` carries the
eighth real argument, `%xmm15` is the prologue's zero). The text says which (`# X171c homes: OFF:REG ...` behind the
prologue), and `tests/tools/homes-check.py` reads the rule from the native text a second time.

- System V has no callee-saved vector register, and C code compiled at x86-64-v4 takes `%xmm16` to `%xmm31` as scratch
  (glibc's EVEX functions do). Every call of the routine's text, whatever it calls, has the homes stored to their
  slots before it and taken again behind it (`line` in `amdsysv.a68`); a task's thunk, which has a frame of its own,
  has none. `tests/ffi/homes.a68` calls a C function compiled at the build's level that leaves all ones in every vector
  register it may take.
- While a packed map runs the homes are in their slots: the map's registers are `%xmm0` to `%xmm14` and its leaves read
  the slots; the homes are stored before the map and taken again where it leaves for the loop's exit or for the scalar
  loop (`write_map`'s `leave`).
- A variable gets a home where every reader of a load absorbed into it serves a register (moves, the real arithmetic,
  comparisons and functions, uniting, displays, calls and the yield; not the lengthening, which reads on the x87
  stack), and where it is read and written at least twice as often as the routine calls, each weighed by the depth of
  the loops it stands in (eight a level). Without that rule ten variables used once before a loop that calls a routine
  at every turn made the loop 44 % slower (`tests/simd/homes_calls.a68` holds that they get none).
- And in every loop that holds a call at its own level, its loads and stores that run at every turn of that loop (at
  the loop's own level, not behind a forward branch to a label of the loop) are at least twice the calls there. Static
  weights count a use in a branch taken once in a thousand turns, or in an inner loop that runs no turn, as if it ran:
  twelve homes used only in a rare branch, stored and taken again around the call of every turn, made a loop 1.7 times
  slower (the review of X171c). `tests/simd/homes_rare.a68` holds the shapes: a rare branch, an inner loop of no turns,
  parameters read in a rare branch, one read a turn (none), a variable read and written at every turn (a home).
- A call that never returns (the real check's failure and the other failures of the runtime) has no moves around it:
  the routine is left for good there.
- A real division is written in place (`div_real_xmm`): its zero test on the divisor's bits fails as the runtime's
  division fails (`division by zero`, `real division by zero`) where the real check is on. It was a call of
  `pa_x_div`, which put a call into every loop that divides: the Mandelbrot iteration's loop over the points, Newton's
  steps. The x87 quotient of the `LONG` sizes (`div_real_x87`, X183) compares its divisor with zero on the x87 stack
  where the real check is on, empties the stack and fails alike (it made an infinity that the check called a real
  overflow).
- Homes come with `--opt` for variables (without it a variable is a name, not a slot); a `REAL` parameter or identity is
  a slot and may get a home without `--opt` too, and so in the compiled session, which has no `--opt`.
- From x86-64-v4 on, where the homes live in `%xmm16` and above, the scalar SSE instructions are written in their VEX
  forms (`sse`), and the lines that name a home in EVEX forms: beside such a home a legacy SSE instruction waits for the
  whole register it writes (newton: 0.35 s in legacy forms beside the homes, 0.23 in VEX forms, 0.28 without homes). At
  x86-64-v3 the homes are `%xmm8` to `%xmm14`, and the VEX forms are written in the routines that have homes only
  (beside the homes the legacy forms wait at x86-64-v3 too: with them mandel kept a fifth of its gain there); elsewhere
  they stay legacy: alone the VEX forms gain nothing (prints 0.63 s and 0.80 s on either side by where the code lies),
  and at x86-64-v3 they cost a loop that calls a small routine at every turn up to 8 % (the review's placement grid of
  `rare`, `build/validation/x171/place_rare`). At the baseline every form is legacy.

What it gains (the review's table, `build/validation/x171/review_c/work/time_c.py`: the least over eight shifted copies
of each text, the least of five runs, one processor, seconds; the build before beside it): with `--opt`, `acc` (two sums
over a row) 1.01 to 0.87, `mandel` 0.37 to 0.31, `newton` (twelve steps of a square root, each a division) 0.23 to 0.16,
`callin` (a routine called at every turn) 0.10 to 0.09, `recur` (a recursion whose routine has homes) 0.20 to 0.18, at
x86-64-v4 and x86-64-v3 alike (`build/validation/x171/time_final`). The shapes of the rule (a rare branch, an inner loop
of no turns, parameters in a rare branch) and the programs without homes are within the spread of placement; without
`--opt` the variables are names and only parameters and identities may have homes.

Integral values, and values that another routine reaches, get no home: they stay in memory.

### `ENTIER` and `ROUND` in place, and a routine's cold part (X187)

**In short.** `ENTIER` and `ROUND` of a `REAL` and the shorter sizes are a few instructions and one comparison in
place; a real beyond the integers, an infinity or a NaN jumps to the routine's cold part, which lies in
`.text.unlikely`. Within the integers they cost no more than the call they replaced; beyond them, and where such
reals mix with others, a mispredicted branch.

The rule is `spec/manifest.md` section 7 (beside D26): the exact floor, or the integer next to the real with halves
away from zero; beyond the result's integers the low bits of that integer, 0 for an infinity and a NaN, and under the
overflow check `F-integral-overflow`.

- In place (`amdsysv.a68`, the alternative `real entier, floor, round` of the generic group): `ENTIER` is `vroundsd $9`
  and `vcvttsd2siq` from x86-64-v3 on; at the baseline `cvttsd2siq`, `cvtsi2sdq`, `ucomisd` and `sbbq` (the integer
  toward zero, less one where it lies above the real). `ROUND` is the real plus the real below a half with the real's
  sign (`andpd`, `orpd`, `addsd`), converted toward zero. The conversion yields the least integer for every real it
  cannot convert; `cmpq $1` overflows for that value alone, and `jo` goes to the cold part.
- The cold part: lines written through `cold_line` go into a buffer of their own, which `emit_routine` writes behind
  the routine into `.text.unlikely`, with a frame description of its own that gives the body's frame (a debugger's
  backtrace goes through it). Under the overflow check it tells -2^63, which is in range, from the rest and calls the
  failure; without it it works out the low bits from the exponent and the significand and jumps back behind the
  conversion. Any path that a loop never takes may go there.
- Nothing is called that returns, so `xh_calls_at` counts no call and a loop's `REAL` homes stay in their registers
  (`tests/simd/homes_whole.a68`).
- Through C the same form (`pa_entier`, `pa_round` in `rt/c/pa68rt.h`): the C compiler's floor, an `asm` statement for
  the conversion (C's cast is undefined beyond the integers, and gcc folded such a constant modulo 2^64; the
  conversion builtin made gcc move the operand through a vector first), and one comparison, behind which
  `pa_low_of` or `pa_beyond_ints` are called, never put in line.

What it costs (the review's cells, `build/validation/x187/repair/timing_final/`: rows of a million reals and a chain in
which the result feeds the next operand, nine rounds, the median of the ratios within a round to the build before,
which called the runtime for every operation; the in-range cells also at seven placements of the native text and
eight of the C object):

- Within the integers natively: `ENTIER` of a `REAL` 0.88 in a row (0.91 to 1.02 over the placements, 0.94 with
  `--opt`), 0.85 to 0.88 in a chain; `ROUND` 0.69 to 0.72; the shorter sizes 0.64 to 0.70 (fitted in place). At the
  baseline (`--cpu=x86-64`, no `vroundsd`) 1.00 to 1.03 in a row and 1.08 to 1.09 in a chain, where the conversion back
  to a real and its comparison lie on the chain (the fraction told from the real's bits by integer instructions instead
  was as long and took twice the time in a row). Through C 1.02 to 1.03 for `REAL` and 1.05 to 1.06 for `SHORT REAL`,
  1.00 to 1.05 in a chain; with `--opt` a tight loop takes 1.16 to 1.26 at every placement: gcc vectorizes neither
  build's loop, and the loop's text differs by the comparison and its branch.
- Beyond the integers natively `ENTIER` of a `REAL` 1.16 to 1.23 (random signs 1.22), on mixed data 1.6 to 1.7 with one
  real in ten beyond and 3.8 to 4.1 with one in two (the branch is mispredicted half the time); `SHORT REAL` 0.91 to
  1.03, 1.09 to 1.16 and 2.6 to 2.8. `ROUND` stays below the build before (0.77 to 0.99), which called libm's `round`.
  Through C `ENTIER` beyond 2.0 to 2.3, mixed 2.0 to 2.3 and 5.8 to 7.4 (a call out of line); `ROUND` beyond 1.13 to
  1.57.
- A routine of 200 operations grows by 9.8 % in line (12.2 % with `--opt`, 11.1 % at the baseline), and its cold part
  (10.6 to 15 KB) lies apart.

Three forms were measured in X187's repair round (`build/validation/x187/repair/forms_table.txt`): the low bits worked
out beside the conversion and taken by `cmovo`, as integers (A) or by reals (B), and the branch to the cold part (W, as
built). A and B branch on nothing: on mixed data they cost 1.09 to 1.43 times the build before where W costs 3.9, but
within the integers 1.05 to 1.45 natively where W costs 0.91, through C twice the build before (the mask became a
branch), and a routine of 200 operations grew by a fifth to a third in line. The build before was a floor and a
conversion that gave a wrong value beyond the integers; a correct form without a branch adds the low bits' work to
every operation, which in range nothing pays back.


### What a jump over a declaration costs (X140, X202, X220f)

**In short.** A declaration that a jump may pass over has a mark, a truth value in a slot of the frame of the routine
that elaborates its serial clause, set FALSE where the clause begins and TRUE behind the declaration; an application the
effects pass marks tests it (a load, a comparison and a branch), and the optimiser moves no code out of a loop, so a
loop that only reads such a value pays at every turn. A module's prelude defines no label of its own (Foundation §4.10,
`E-SYN-54`; X220f): the one clause whose declarations a jump of its own may pass over and something outside it applies
is an input of a session, whose later inputs test the mark as any application does. What X202 built for the module's
prelude went with X220f (a module on the stack handed such a declaration on as a structure of the mark and the value;
the table below is X202's, of that form, kept for its figures), and what it left stays: the register homes ask in one
pass whether a slot's fused accesses meet a register (`fused_fit` in `amdsysv.a68`), and the optimiser takes `select`
of a `display` as the displayed value and a branch on a constant truth value as a branch or none (`src/ir/opt.a68`).

X202's account, as it stood. Only a program with a jump to a label of a module's prelude paid. Every declaration such a jump may pass
over has a mark, a truth value in a slot of the module's frame, set where the prelude begins and behind the
declaration; an application of the declaration outside the module's text tests it; a module on the stack hands the
declaration to the clause that accesses it as a structure of the mark and the value. A test is a load, a comparison
and a branch, and the optimiser moves no code out of a loop, so a loop that only reads such a value pays at every
turn.

- The mark handed on (`intern_marked` in `src/sema/modes.a68`, `handed_mode` and `united_load` in `src/ir/lower.a68`):
  `STRUCT (BOOL, M)` with selectors no program can write (-21, -22), built without a branch where the module hands it
  on (the value of a declaration that is not elaborated is what its slot holds and is never taken out); outside the
  module's text the mark is selected, a FALSE one fails, and the value is selected. The first form, a union with
  `VOID`, took a real `VOID` for "not elaborated" and, where the mode was itself a union, made a union of a union
  that no conformity test of the compiled engines matched (the review of X202, F2 and F3).
- A call in place of a routine onto C reads no slot: `handed_test` takes the handed value out for the test alone.
- Where the optimiser has put a call of a module on the stack in place, the structure is displayed and taken apart
  in one routine: `select` of a `display` is the displayed value, and a branch on a constant truth value (the jump's
  condition, `BOOL go = FALSE`) is a branch or none (`src/ir/opt.a68`).

The table: the review harness's `timing.py` (the programs `t_*_jump.a68` against the same without the jump, a loop of
300 million turns or 20 million calls; seven rounds under the heavy lock, the least of three runs of each, the median
of the ratios within a round). *stack*: a module of the program's range, on the stack; *static*: a packet accessed
once; *value*: `s +:= x` in a loop; *routine*: `s +:= f (i)`; *invoke*: a routine that accesses the module, called in
a loop.

```
form   what    engine          jump s  nojump s   ratio (median of rounds)       min..max
stack  value   native           0.585     0.471                      1.235  1.220..1.273
stack  value   native-opt       0.268     0.149                      1.802  1.798..1.861
stack  value   c-opt            0.090     0.132                      0.677  0.673..0.686
stack  routine native           1.231     1.069                      1.144  1.139..1.154
stack  routine native-opt       0.997     0.734                      1.364  1.348..1.383
stack  routine c-opt            0.448     0.452                      0.999  0.927..1.031
stack  invoke  native           0.331     0.222                      1.486  1.466..1.507
stack  invoke  native-opt       0.057     0.054                      1.068  1.053..1.075
stack  invoke  c-opt            0.031     0.032                      0.998  0.917..1.053
static value   native           0.578     0.474                      1.213  1.204..1.223
static value   native-opt       0.261     0.196                      1.331  1.319..1.358
static value   c-opt            0.140     0.132                      1.070  1.021..1.128
static routine native           1.141     0.848                      1.330  1.189..1.351
static routine native-opt       0.274     0.206                      1.326  1.253..1.420
static routine c-opt            0.260     0.132                      1.958  1.950..1.968
```

What the ratios mean. A ratio compares X202's build with itself, with and without the jump. *stack value*
natively with `--opt`: the loop reads the mark and the value from the structure the clause was given at every turn,
0.4 ns; against main's build, which tests nothing, the program with the jump takes 0.26 s where main's took 0.19 to
0.20 s, and the program without it 0.14 s (the constant branch folded). *stack invoke* natively with `--opt` was 2.65
with the union of the first form: the folds leave the load of the mark and its branch. *static routine* through C
with `--opt`: the C compiler reloads the mark of the packet's frame at every turn behind the store to `s`, which may
alias it. Through C *stack value* with the jump is faster than without (0.68): put down to placement, as the review
did, not narrowed.

What a compilation pays: the native text of an application outside the module's text grows by its test (eight IR
instructions, about 60 lines with their `.loc` and comment lines); 3000 applications of 3000 such declarations take
the bootstrap stage's native compilation 1.07 s where main took 1.00 s (6000: 2.35 s, main 2.67 s; one table beside
other work), and 1.47 GB where main took 0.98 GB (the stage frees nothing; linear in the applications). Main's own
time had a square term: the register homes asked, slot by slot, whether a slot's fused accesses meet a register by a
scan of the whole routine; they ask it in one pass now (`fused_fit` in `amdsysv.a68`), and the native texts of the
tests are those of before.


## Part 5: The reference interpreter as a native program

### What a frame costs: the interpreter's `hole` (X101)

**In short.** The interpreter PA/68 builds pays for its frames as every program does: its one clause of 180
alternatives became 180 routines, and its frame for an operator went from 142 KB to 8.

The reference interpreter is a PA/68 program, and the one that PA/68 builds (stage 1: what a self-hosted system runs,
and what `make check-fp-stage1` runs) pays for its frames as every program of PA/68 does: the native emitter gave
every declaration and every value of a routine a place of its own in the routine's frame, also where two of them stand
in alternatives of a choice that never live at once (since X129 values that are never needed at once share places: the
section of that name), and the prologue clears the frame at every entry.

- The interpreter's routine `hole` (`src/engine/interp.a68`) is entered for every hole of the interpreted program,
  which is every operator and every routine of the prelude that is an intrinsic. It was one case clause over the 180
  groups of holes: a frame of 142 016 bytes, cleared by one string store at every entry, with 21 calls of the runtime
  for the slots that hold rows.
- Counted in the native text (a counter behind the entry of every routine) on eight interpreted programs of some
  seconds each, that one frame was 59 to 78 % of everything the prologues of a run cleared wherever a program has
  operators, and timed (a copy of the native text in which that store is made twice) the clearing was 0.3 to 1.0 s of
  the 2.6 to 4.4 s of a run, a twelfth to a quarter (two texts that differ by one instruction also differ by up to a
  tenth on a program that enters `hole` 208 times, by where their code lies: the table below is the measure).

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
stage, 562 once more with the optimiser, 881 on the interpreter that PA/68 builds natively and 881 on the one through
C): what they print, what they say, their status and what they leave are the same (at stage 1, 5 programs natively and
3 through C ended on one side only within the comparison's time or under its cap on memory, and are the same when run
again alone; 9 natively and ten through C end on neither side and say nothing: tests written for the compiled engines,
and the programs of the test set that its table has the reference engine skip).

- And by a defect for each of the 180 alternatives (the handler left out: nothing done, an undefined value yielded) on
  the same programs: 165 are told, 15 belong to holes that no test enters.
- Of those, eleven are names of the catalogue that no unit of the standard environment has as the body of a routine,
  so that no program can reach them; four are of the layer of GNU names: `string_to_int` and `string_to_real`, which
  the reference interpreter alone had (since X207 the GNU layer's `string_to_real` is prelude text over the hole
  `text to real`, GNU Algol 68 has no `string_to_int`, and the two holes are names of the catalogue that no unit has
  as a body), the one alternative of `gets` and `getchar`, which no engine has, and `perror`,
  which every engine has alike and no test asks yet (the roadmap); `tests/run/holes_reached.a68` and
  `holes_assert.a68` ask the sixteen alternatives that no test had entered and the twenty-six that the prelude's own
  elaboration enters and no test had read.

### What an instruction asks of the reference interpreter: denotations and modes (X104)

**In short.** A denotation is converted once and its value kept; the canonical mode of a mode is read from a row made
once a run.

The reference interpreter converted the text of a denotation every time its instruction was executed (a real by
the exact reader of NUMTEXT, an integer digit by digit, a long one in 128 bits), and every handler asked the mode
table for the canonical mode of a mode, which walks the aliases at every asking. Now `op_const` keeps the value of
its first execution (a value is never changed where it lies, so it is the next execution's too), except for a
string, which costs no conversion; and `canonical_of` answers from a row made once a run for the modes the table
has when the run begins (the table only grows while a program runs, and an entry keeps its canonical mode; a mode
made later would be asked of the table, and no program of the tests makes one). The benchmarks of X101, the least
of five runs taken in turns, before and behind:

| interpreted program | stage 0 before | behind | stage 1 before | behind |
|---|---|---|---|---|
| integer operators in a loop | 0.68 s | 0.59 s | 2.81 s | 2.25 s |
| real operators and functions | 0.69 s | 0.40 s | 3.46 s | 1.49 s |
| `LONG INT` and `LONG REAL` operators | 1.32 s | 0.48 s | 3.70 s | 1.66 s |
| strings and rows | 0.72 s | 0.64 s | 2.73 s | 2.40 s |
| `put`, `whole`, `fixed`, a format | 0.98 s | 0.92 s | 2.98 s | 2.71 s |
| a recursion (`fib (26)`) | 0.70 s | 0.64 s | 2.00 s | 1.49 s |
| a `DPAR FOR` over a row | 1.43 s | 1.37 s | 3.42 s | 3.05 s |
| calls of the program's own routines (the control) | 1.34 s | 1.26 s | 3.42 s | 3.15 s |

(The integer loop at stage 0 read 0.55 s for the build before in that table once; ten more runs in turns gave 0.68
to 0.71 against 0.59 to 0.62.) What it costs: a row of an integer for every instruction of the program and its
prelude, made at every run, and the values kept; a program of one line holds what it held. `make check-fp-stage1`
holds it (`tests/tools/constcost-check.py`): a loop that adds denotations takes at most 1.25 times one that adds
the same values through identities, on the interpreter of the bootstrap stage and the one PA/68 has built (the
build before takes 1.6 times). `tests/run/denotations_kept.a68` executes denotations of every kind again and again
and changes what they gave.

### What a value of the reference interpreter is (X105)

**In short.** A value of the interpreter is a union as large as its largest constituent: the 128-bit word became a
name of one, and a value went from 144 bytes to 32.

`Value` (`src/engine/values.a68`) is a union, and a united value is as large as its largest constituent and the mark
wherever it is copied: in a register, a slot, a cell, an argument, a result.

- Its largest constituent was the structure of a 128-bit word, `Wide` (eight limbs of the host's `LONG INT`): 128
  bytes in the interpreter PA/68 builds, where `LONG INT` is 128 bits, so that every value of that interpreter was 144
  bytes, and 72 in the bootstrap compiler's. The union holds `REF Wide` now, a word made on the heap by `boxed_wide`
  where a 128-bit result is made and never changed afterwards (a conformity clause gave the structure as a value
  before, so no text assigns to a word's limbs), and a value is a `LONG INT` or a `LONG REAL` and the mark: 32 bytes,
  16 at the bootstrap stage.
- `fit_as` passes a word that is one already on as it is. The price is a block of the heap for every 128-bit result.
- The benchmarks of X101, the least of five runs taken in turns, each on one processor (a run that lands on a
  processor that has been idle reads up to a fifth slower on this machine: the same user time alone, beside busy
  processors and sharing one with a busy program), before and behind:

| interpreted program | stage 0 before | behind | stage 1 before | behind |
|---|---|---|---|---|
| integer operators in a loop | 0.50 s | 0.42 s | 2.20 s | 1.72 s |
| real operators and functions | 0.34 s | 0.30 s | 1.44 s | 1.18 s |
| `LONG INT` and `LONG REAL` operators | 0.39 s | 0.38 s | 1.40 s | 1.24 s |
| strings and rows | 0.65 s | 0.54 s | 2.54 s | 2.02 s |
| `put`, `whole`, `fixed`, a format | 0.97 s | 0.62 s | 2.90 s | 2.21 s |
| a recursion (`fib (26)`) | 0.55 s | 0.38 s | 1.61 s | 1.24 s |
| a `DPAR FOR` over a row | 1.09 s | 0.87 s | 3.03 s | 2.36 s |
| calls of the program's own routines (the control) | 1.22 s | 0.91 s | 3.34 s | 2.65 s |

What a run holds is less too.

- The interpreter of the bootstrap stage keeps what it allocates, and copies of values were a good part of it: the
  program of transput held 2.2 GiB at its end and holds 0.95 GiB, the loop of integer operators 766 MiB and 574 MiB,
  the loop of 128-bit integers what it held (616 MiB and 609 MiB: a box for each result where a value of 72 bytes was
  copied).
- At stage 1 a cell is 48 bytes where it was 160: a program that fills a row of 200 000 integers holds 136 MiB at its
  largest where it held 206 MiB, and allocates 291 MiB in all where it allocated 427 MiB.
- `make check-fp-stage1` holds the size (`tests/tools/interpframes-check.py`): `set_reg` is given its value on the
  stack, and its prologue copies at most four words of it (the build before copies eighteen); a constituent that makes
  a value larger again fails there.
- `tests/run/wide_words.a68` hands words on in the ways the tests had not (words alive at once, an element, a field, a
  parameter, a result, a union, a name assigned afterwards) and asks the operations that yield their operand as it is
  and the bounds of the sizes.

### What step and hole do rarely (X106)

**In short.** What `step` and `hole` do rarely stands in routines of their own, so that their frames hold only what
every instruction needs.

`step` is entered for every instruction and `hole` for every operator, and the frame of each held the places of
what it does rarely: the trace line, the three refusals behind an instruction (a bound beyond the integers, a row
beyond the address space, an index the host cannot hold), the path of the 128-bit sizes, the messages of the
failures. Their prologues were half of the samples of `step` and a third of those of `hole` (X105's profile). Those
are routines of their own now (`refused_behind`, `hole_wide`, `hole_failed`), entered where they are taken; the
predicates that `AND` elaborated whole at every operator (`name /= "assert"`, `bits_abs (name)`, `finite_real`)
are asked where the condition before them holds; the trace line is written by the loop that calls `step` (`run`,
`traced`), because a small routine is put in place by the optimiser and its places would be in `step` again.
`step` is small enough then to be put in place in `run`, and `run` in the routines that run a task (`run_program`,
`schedule`, `dpar`, `dpar_for`, `await`): no frame is entered for an instruction. `hole` has 4800 bytes where it had
5856. The benchmarks of X101, the least of five runs taken in turns, each on one processor:

| interpreted program | stage 0 X105 | X106 | stage 1 X105 | X106 |
|---|---|---|---|---|
| integer operators in a loop | 0.41 s | 0.37 s | 1.74 s | 1.50 s |
| real operators and functions | 0.29 s | 0.28 s | 1.19 s | 1.06 s |
| `LONG INT` and `LONG REAL` operators | 0.38 s | 0.36 s | 1.26 s | 1.18 s |
| strings and rows | 0.54 s | 0.51 s | 2.03 s | 1.82 s |
| `put`, `whole`, `fixed`, a format | 0.62 s | 0.58 s | 2.23 s | 1.99 s |
| a recursion (`fib (26)`) | 0.38 s | 0.36 s | 1.27 s | 1.11 s |
| a `DPAR FOR` over a row | 0.85 s | 0.81 s | 2.38 s | 2.22 s |
| calls of the program's own routines (the control) | 0.90 s | 0.86 s | 2.69 s | 2.45 s |

`tests/tools/interpframes-check.py` takes a label of `step` without a body for "put in place" (and fails where step
has neither), `tests/run/fail_invalid_real.a68` asks a message of `hole` that no golden asked, and
`tests/run/fail_wide_overflow.a68` an overflow of the 128-bit path under the overflow check, which no test asked (a
planted defect lost it unseen). What is done and in which order is the same: the A/B of the interpreters over
everything, and the traces of five programs at both stages byte for byte.

### What the interpreter an installation ships pays (X179)

**In short.** The interpreter and the session that PA/68 builds (what an installation ships, D108) handed the mode table
over by value, looked up a routine's record for every register, made blocks of the heap for the arguments of every
operator and call, and decided again at every operator what kind of hole it was; and the lexer compared every bold
word with every reserved word. The table is handed on by its name now, the rest is kept or made once: a program of one
line takes 0.72 of its time, a loop of operators 0.69, a session 0.70. What is left is the native code in
general (the last part of this section).

The interpreter that PA/68 builds runs every program of the checks as the bootstrap stage's does, and took
1.8 times its time on a program of one line and 4.4 times on a loop of two million turns
(`build/validation/x179/m`). A profile by samples (`plan/scratch/x179/samp.sh`, `prof.py`: gdb stops the program every
few milliseconds, the samples are placed in their routines, in a routine's prologue or body, and on source lines) named
what it pays:

- The mode table (`ModeTable` of `src/sema/modes.a68`) was a structure of seventeen names and fourteen integers, 384
  bytes in the code PA/68 compiles, and every routine of the front end, the lowering, the emitters and the interpreter
  took it as a value parameter, the smallest accessors too (`resolve`, `canonical`, `kind_of_mode`, `child`, `arity`,
  `deflex`): a call copied it onto the stack, the callee copied it into its frame, and the frame, which held its names,
  was cleared at the entry. `resolve`, five instructions of work, had 11.7 % of the samples of a program of one line,
  58 % of them in its prologue, and the interpreter asks the table at every operator. X179a: `ModeTable` is a name of a
  record `ModeStore`, made once by `build_modes`; selected through the name, a row of the record is a name of a
  flexible row and an integer a name of an integer, as the fields were, so no text that reads or changes the table
  changed. The fields were names before: what a routine interned into its copy of the table the caller saw already,
  and no routine built a second table. `canonical` answers a mode that is no alias from its own entry without calling
  `resolve`.
- The interpreter's registers were a row from 1 per activation, and `reg` and `set_reg` looked up the routine's record
  for its first instruction at every operand (a tenth of an interpreted loop's samples); `ld` and `st` walked the static
  links through `frame_up` for the routine's own frame; `slice` made five local rows for `a[i]`; and every activation
  got a block of sixteen integers for its environs, also one that declares nothing. X179b: the registers are indexed by
  the instructions of the routine (the value of instruction i lies at i), `ld` and `st` of depth 0 take the
  activation's frame, one subscript of a row of one dimension is taken by itself (what it yields and how it fails are
  the general path's), and the environs are made at the first environ.
- Every operator of the interpreted program made a block of the heap for its arguments (`arguments`), and `hole` asked
  for the hole's code and size, its name as a string, whether its result is LONG and, behind the handler, the mode's
  canonical entry, kind and size (`fit`): at every execution. X179c: the facts of a hole instruction that its symbol
  and mode decide are made at its first execution and kept, packed into its word of `const_at`, the row of an integer
  an instruction that X104 keeps for constants (an instruction is a constant or a hole, never both): a hole costs no
  storage of its own (its code and size prefix are read from the memos by the symbol); the arguments of an operator
  and of a call are local rows; the name is asked where it is said or tested. The first form kept a structure for
  every hole instruction executed in a row that doubled, about 85 bytes each for the whole run, which the review of
  X179 found.
- The lexer's `classify_range` called `range_is` for every reserved word, up to 68 times for a bold word that is none.
  X179d: a reserved word is compared only where the bold word has as many letters (underscores dropped) and the same
  first letter folded.

The least of five runs taken in turns, each pinned to one processor (`plan/scratch/x179/table.py`,
`table_items.sh`; 2026-12-04, 09:27 to 09:40, under the heavy lock, on the base 00a20c0, whose interpreter is the one of b9f8c05b), the interpreters of stage 1 of the build before and behind each item, and those of stage 0
before and behind all four:

| interpreted program | `--opt` | stage 1 before | behind X179a | X179b | X179c | X179d | behind / before | stage 0 before | behind |
|---|---|---|---|---|---|---|---|---|---|
| a program of one line |  | 0.230 s | 0.177 s | 0.174 s | 0.176 s | 0.165 s | 0.72 | 0.126 s | 0.111 s |
| a program of one line | with | 0.283 s | 0.230 s | 0.229 s | 0.228 s | 0.215 s | 0.76 | 0.163 s | 0.151 s |
| a subscript and `MOD` in a loop (2 million turns) |  | 3.67 s | 3.43 s | 2.50 s | 2.43 s | 2.53 s | 0.69 | 0.839 s | 0.475 s |
| a subscript and `MOD` in a loop (2 million turns) | with | 3.02 s | 2.88 s | 2.10 s | 2.05 s | 2.06 s | 0.68 | 0.785 s | 0.450 s |
| integer operators in a loop |  | 1.06 s | 0.958 s | 0.832 s | 0.800 s | 0.799 s | 0.75 | 0.344 s | 0.208 s |
| integer operators in a loop | with | 0.902 s | 0.830 s | 0.751 s | 0.709 s | 0.699 s | 0.77 | 0.352 s | 0.231 s |
| real operators and functions |  | 0.721 s | 0.628 s | 0.545 s | 0.533 s | 0.525 s | 0.73 | 0.240 s | 0.170 s |
| real operators and functions | with | 0.632 s | 0.565 s | 0.508 s | 0.492 s | 0.488 s | 0.77 | 0.263 s | 0.197 s |
| `LONG INT` and `LONG REAL` operators |  | 0.799 s | 0.740 s | 0.713 s | 0.695 s | 0.687 s | 0.86 | 0.324 s | 0.282 s |
| `LONG INT` and `LONG REAL` operators | with | 0.790 s | 0.737 s | 0.726 s | 0.708 s | 0.701 s | 0.89 | 0.361 s | 0.318 s |
| strings and rows |  | 1.33 s | 1.21 s | 1.06 s | 1.04 s | 1.04 s | 0.78 | 0.481 s | 0.354 s |
| strings and rows | with | 1.31 s | 1.19 s | 1.07 s | 1.05 s | 1.05 s | 0.81 | 0.521 s | 0.392 s |
| a row of strings |  | 0.435 s | 0.369 s | 0.318 s | 0.315 s | 0.306 s | 0.70 | 0.178 s | 0.149 s |
| a row of strings | with | 0.452 s | 0.391 s | 0.350 s | 0.348 s | 0.339 s | 0.75 | 0.213 s | 0.184 s |
| a row of structures |  | 0.640 s | 0.545 s | 0.464 s | 0.447 s | 0.443 s | 0.69 | 0.220 s | 0.162 s |
| a row of structures | with | 0.609 s | 0.523 s | 0.450 s | 0.449 s | 0.434 s | 0.71 | 0.253 s | 0.196 s |
| `put`, `whole`, `fixed`, a format |  | 1.09 s | 0.983 s | 0.831 s | 0.822 s | 0.817 s | 0.75 | 0.402 s | 0.323 s |
| `put`, `whole`, `fixed`, a format | with | 0.999 s | 0.898 s | 0.787 s | 0.773 s | 0.777 s | 0.78 | 0.414 s | 0.343 s |
| a recursion (`fib (26)`) |  | 0.764 s | 0.696 s | 0.622 s | 0.612 s | 0.597 s | 0.78 | 0.332 s | 0.235 s |
| a recursion (`fib (26)`) | with | 0.816 s | 0.743 s | 0.674 s | 0.656 s | 0.650 s | 0.80 | 0.379 s | 0.275 s |
| calls of the program's own routines |  | 2.01 s | 1.90 s | 1.52 s | 1.53 s | 1.53 s | 0.76 | 0.892 s | 0.626 s |
| calls of the program's own routines | with | 0.735 s | 0.673 s | 0.560 s | 0.573 s | 0.556 s | 0.76 | 0.317 s | 0.256 s |
| a `DPAR FOR` over a row |  | 1.74 s | 1.65 s | 1.41 s | 1.40 s | 1.40 s | 0.81 | 0.824 s | 0.777 s |
| a `DPAR FOR` over a row | with | 1.71 s | 1.61 s | 1.42 s | 1.39 s | 1.40 s | 0.82 | 0.917 s | 0.716 s |
| a session of 13 inputs (`pa68i`) |  | 4.21 s | 3.21 s | 3.20 s | 3.19 s | 2.95 s | 0.70 | 2.90 s | 2.62 s |

Over the run tests and the corpora (1092 programs, `plan/scratch/x179/measure_run.sh`, `table_run.py`) the
interpreter of stage 1 takes 0.72 times its time before (the median of the programs), 1.16 times the
stage-0 interpreter's (1.53 before), and its largest resident set is 80 MB at the median
(82 before; at most 201 MB, 210 before; one run's figure moves by three megabytes
from run to run). The stage-0 interpreter, which keeps what it allocates, gained too: a loop of operators and
subscripts allocates nothing a turn there now (735 bytes before), a call 250 bytes (610), and the median program takes
0.94 of its time.

What the collector says (`PA68_GC=verbose`: a program's peak heap and what it allocated in all, the same in every run;
`plan/scratch/x179/account.py`, the 461 programs of `tests/run` and `tests/transput` at stage 1, plain and with `--opt`
given to the interpreted program): no program allocates more in all behind any item. In all they allocate 0.00 % less
behind X179a, 0.34 % less behind X179b (0.19 % with `--opt`), 14.0 % less behind X179c (10.0 %), and nothing more
changes behind X179d; the sum of their peaks falls by 2.3 % (0.8 % with `--opt`). A peak is the heap at a collection,
and the collections fall elsewhere where less is allocated: some peaks rise. Behind X179a, 31 programs with `--opt`
reach a peak about 9 KiB higher (`abandon_cancel.a68` 526 KiB); behind X179b, `jump_releases.a68` with `--opt` 7.8 MB
higher (4.8 %); behind all four, plain, `format_kept.a68` 353 KiB and `pictures.a68` 299 KiB higher (0.4 %), with
`--opt` `library_hint_taken.a68` 79 KiB and the 9 KiB of X179a. The review measured the stage-1 session's transcripts
too: `foreign.in` 959 KiB higher with a collection more, `bodies_m2e.in` 660 KiB (X179a). A hole instruction costs no
storage of its own: a program of 8000 lines of `x := - x` allocates 954 KiB less in all than before X179 (the first
form of X179c 613 KiB more).

What is checked. `tests/tools/interpframes-check.py` (in `make check-fp-stage1`) reads from the native text that the
accessors of the mode table copy at most four words from the stack in their prologues (48 before), and reads the size
of a value from `copy_value` (`set_reg` is one subscript now and the optimiser puts it in place everywhere).
`tests/tools/interpalloc-check.py` (in `make check-shipped`) takes the collector's account of the stage-1 interpreter
(`PA68_GC=verbose`: what a program allocated in all, the same in every run) at two sizes of a loop: an interpreted
operator allocates at most 16 bytes a turn (nothing now, 832 before), a call at most 480 (432 now, 960 before), and
a hole instruction executed once costs the run at most 4 bytes (nothing now; 112 bytes on the build before and 197 in
X179c's first form, on 4000 lines of straight-line code).
`tests/run/subscript_one.a68` and `fail_subscript_above.a68`, `fail_subscript_below.a68` ask one subscript in the
shapes that tell its place; `tests/repl/later_modes.in` names in later inputs the modes earlier ones made. That nothing
else changed was judged by the dumps of the front end's passes (pa68coerce, pa68scope, pa68ir) over the corpora, the
tests, generated programs and mutants, the texts the compiler writes natively and through C for every run test and for
itself, the interpreters' A/B over everything at both stages, both fixpoints, the lexer's tokens of every text in six
profiles, and planted defects (`plan/scratch/x179/defects_x179.py`).

What is left is the native code in general, and it is the emitter's (the roadmap, "Native emitter and optimiser"). An
interpreted instruction costs about 54 (78 before) ns at stage 1 and 8 (16 before) ns at stage 0, whose code GNU Algol 68 compiles
through GCC. In the interpreted loop behind X179 a sixth of the samples are prologues and a fifth the dispatch in
`step`. A routine entered clears the cells of its frame that may point (most temporaries are names: a selection through
a name, a row's descriptor), links the collector's chain and counts an environ's age; a structure given as a value
parameter is copied twice, onto the stack and into the callee's frame (two `Value`s for every hole handler); a field of
an element of a row value copies the whole element first (`op OF instrs[pc]` in `step` copies 48 bytes); a row of an
enclosing routine that is read copies its descriptor into the frame; and a small routine called from many places is
put in place only within `inline-growth`.
