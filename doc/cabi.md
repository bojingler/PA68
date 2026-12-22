# The C representation and runtime ABI (engine E2)

The C backend (`src/backend/cgen.a68`, driver `pa68c`) turns the typed IR (`doc/ir.md`) of one
program into one C11 translation unit. The unit is self-contained apart from two libraries: the
**system layer** `rt/sys` (Rust, the machine and the operating system: memory, files, the process,
the clock) and the **runtime core** `rt/core` (PA/68, compiled by this same backend with
`--runtime`: strings, the Report's conversions, formatless transput). The ABI text every unit
starts with is `rt/c/pa68rt.h`, carried into the backend as `src/backend/cheader.a68` by
`rt/c/gen_cheader.py`. This document is the normative description of the representation; the
native backend (E3) must agree with it bit for bit where values cross between engines.

## Values

| ALGOL 68 | C | notes |
|---|---|---|
| `INT` | `pa_int` = `int64_t` | the platform word (D29) |
| `LONG INT`, `LONG LONG INT` | `pa_wide` = `__int128` | one mode's values; results through `pa_wadd` … `pa_wmod` (wrap-around, D27); a denotation wider than 64 bits is emitted as `pa_wide_lit(hi, lo)` |
| `SHORT INT`, `SHORT SHORT INT`, `SHORT SHORT SHORT INT` | `int32_t`, `int16_t`, `int8_t` | results are computed in `pa_int` and narrowed by `pa_fit_i` (wrap-around, D27; a failure under the `overflow` check); `SHORTEN` of a `LONG INT` is narrowed so by `pa_wfit_i` (X181) |
| `REAL` | `pa_real` = `double` | the platform format (D29) |
| `LONG REAL`, `LONG LONG REAL` | `pa_lreal` = `long double` | the x87 extended format; `pa_ldiv`, `pa_lsqrt` … and the `l` variants of the C mathematical functions; denotations carry the `L` suffix |
| `SHORT REAL` | `float` | binary32; computed in `pa_real` and rounded by `pa_fit_f`, which fails where a finite result has no binary32 value (`doc/floating.md`; until X107 C computed with the floats themselves and an overflow became an infinity unseen) |
| `SHORT SHORT REAL`, `SHORT SHORT SHORT REAL` | `pa_real` holding a value rounded to FP8 E4M3 or FP4 E2M1 by `pa_round_fmt` after every operation (a complex value's parts by `pa_round_pair`, X228) | the storage is a double until the native backend packs them |
| `BOOL` | `pa_bool` = `uint8_t` | 0 or 1 |
| `CHAR` | `pa_char` = `uint32_t` | a code point (UCS-4) |
| `BITS` | `pa_bits` = `uint64_t` | bit 1 is the most significant of the width (RR 10.2.3.8) |
| `LONG BITS`, `LONG LONG BITS` | `pa_uwide` = `unsigned __int128` | `pa_wshl`, `pa_wshr`, `pa_welem` count from bit 1 of 128 |
| `SHORT BITS`, `SHORT SHORT BITS`, `SHORT SHORT SHORT BITS` | `uint32_t`, `uint16_t`, `uint8_t` | masked to the width by `pa_fit_b`; `ELEM` counts from the first bit of the width |
| `VOID` | no storage | a united `VOID` is a tag only |
| `REF M` | `pa_ref` = `{ void *p; int64_t env; }` | a **name**: the storage and the age of its environ; `p == NULL` is `NIL` |
| `PROC` | `pa_proc` = `{ code fn; pa_frame *env; int64_t scope; }` | code plus the frame of its necessary environ (RR 7.2.2.c: the routine the text stands in, or one further out when it needs nothing nearer), so that a routine value that has left the routine that made it never reaches through a frame that has returned. A pure routine that is held as a value and applies what can end has a frame of its own on the heap instead, its frozen environment (Foundation 6.2.2; `capture` in doc/ir.md): link, age, then the captured values; `fn == NULL` is an undefined routine |
| `FUT M` | `pa_fut *` | a task record (`pa_task`, rt/c/pa68par.c): state, scope, thunk, environ, arguments, value, node first, then the scheduling fields; a null pointer is a future that nobody gave a computation (`SKIP`, the initial content of a name), completed with an undefined value of `M` (Foundation §2.13.6): `AWAIT` of it fails at once with `F-undefined-value` (`pa_x_await`, X227) |
| `[] M`, `[,] M`, … | `pa_rowN` = `{ char *data; int64_t off; int64_t lw[N], up[N], st[N]; }` | a **descriptor**: element storage with a byte offset and byte strides per dimension |
| `STRUCT (M1 f, M2 g)` | `struct sK { T1 f1; T2 f2; }` | fields by position; `K` is the canonical mode index, in the unit, of the deflexed mode (RR 4.7.1: a structure with a flexible row inside and the structure without `FLEX` are one value, X128) |
| `UNION (M1, M2, …)` | `struct sK { int32_t tag; union { T1 a1; T2 a2; … } u; }` | `tag` is the 1-based index of the constituent in the flattened union, 0 undefined; the constituents stand in an order of their structure, the same in every compilation; a long real among them is two integers (both below) |
| `FILE`, `CHANNEL` | `pa_int` | a handle into the prelude's file table, a channel number (`doc/transput.md`) |
| `FORMAT` | `struct s9 { pa_row1 f1, f2, f3; }` | a hidden structure: the canonical text, the replicator routines, the format routines (D22) |

Type names (`sK`) are local to a unit; separately compiled units agree by layout, which the C
ABI fixes from the field sequence, and runtime functions are named structurally (below).

**The order of a union's constituents** (M3a). A tag is a place in the list of the canonical union of the
value's mode, so that list has an order that every compilation finds: the mode pass puts the constituents
of every union in the order of their unfoldings, compared exactly to increasing depth (the head of a mode:
its kind, size, `FLEX` or `PURE`, the number of its parts but for a union, the selectors of a structure by
their spelling; then its parts in order, a union's parts as the set of their classes in this same order;
`structural_order` in `src/sema/modes.a68`). The constituents of a union are pairwise not equivalent, and
modes that are not equivalent differ within a depth no greater than the number of classes reachable from
them, so the order is total there. Of two constituents that are one value (a structure with a `FLEX` row
and the same without) the first in that order is kept. Before, the constituents stood in the order of the
text of whichever spelling of the union had the least number, and the compiled session misread a value it
had kept when a later input declared the same union the other way round (`tests/repl/union_order.in`); the
runtime core and a program agree on the transput unions the same way, and separately compiled objects will.

**Environ ages.** `pa_env_counter` counts environs as they are entered; larger is newer and 0
is primal (the heap and the units of the standard environment; the frame of a module that an
access clause invokes takes a fresh age where it is invoked, Companion M 3.4 (5), and a module
behind another of the same clause that one's age, LB 3.6.2.c: the routine's `age_from`). The counter is per worker thread; a task starts with its creator's count, so its
environs are newer than everything it captured, and a worker's ages stay monotone (R0). A name carries the age of the environ its storage
belongs to, a routine value the age of its necessary environ (RR 7.2.2.c: a block, the environ of a loop's control, a conformity
alternative, a clause of labels, a routine's own environ, none when it needs nothing local; inside the body of a task, a PAR unit
or a format the body's frame is the limit, since what the body captured lies there), a future the newest age among the values
its body holds (Foundation 2.13.8; 0 when it holds plain values only), fixed when it is created.
Every dynamic scope check (`check scope`, `check yield`) compares ages, exactly as the reference
engine does (Foundation 2.10, D14). Stowed values have the newest age among their components;
`scope_K` functions compute it for the modes that contain names, routines or futures.

**Flat and stowed values.** A mode is *flat* when a plain store copies a value completely: all
plain modes, names, routines, futures, and structures and unions of flat modes. Rows own element
storage, so every mode containing a row is *stowed*. Dereferencing a name of a stowed mode
copies (`copy_K`: fresh contiguous storage, recursively), so a dereferenced row is the value at
that instant, as in the engine. Values are never mutated: trims, selections and rowing of values
share storage freely.

### A long real inside a union

No union of a C text has a member of type `long double`, directly or inside a structure, and none may be written. The one
exception is `pa_lreal_shape` in `rt/c/pa68rt.h`, which takes a single long real apart.

#### Why

Some C compilers keep a part of a local structure in a register of the type by which the routine reads it (GCC:
[bug 129780](https://gcc.gnu.org/bugzilla/show_bug.cgi?id=129780)). A `long double` has ten bytes of value in sixteen
bytes of storage.

The compiler may then copy the whole union through such a register. If the union holds something else at that moment, the
other six bytes are lost.

- What is lost: the upper bits of a `LONG INT`, the scope of a name, a part of a routine or of a row.
- When: that depends on the compiler, its options and the routine around. A program that runs shows nothing.

#### The stored form

| Constituent | Its type inside the union | In | Out |
|---|---|---|---|
| `LONG REAL`, `LONG LONG REAL` | `pa_lreal_boxed`: two integers of 64 bits, the significand, then the sign with the exponent | `pa_lreal_box` | `pa_lreal_unbox` |
| a structure that holds one | `sK_boxed`: the same fields, the long reals among them as integers | `sK_box` | `sK_unbox` |
| any other | its own type | | |

The long reals of a row or behind a name lie elsewhere, so a row and a name need no second form. A union in a structure
needs none either: by this rule it holds no `long double`.

#### What stays the same

- Size, alignment and the offsets of the fields are those of the type outside the union. The C compiler compares them
  when it compiles the text.
- The ten bytes go in and out unchanged: a NaN keeps its payload, and a signalling NaN stays one.
- The six bytes behind them are zeros. Where a `long double` has sixteen bytes of value (binary128), both integers are
  whole.

#### How it is read, and its tests

On x86-64 `pa_lreal_unbox` loads the ten bytes with one instruction from where the two integers lie. Were the halves put
together in memory first, that load would wait for both stores.

- `tests/tools/unions-check.py` reads the C texts for a `long double` in a union.
- `tests/native/box_test.c` compares the two ways of reading bit for bit.

## Storage

* `HEAP` generators and every stowed value (deref copies, displays, concatenations) allocate from
  the heap (`pa_heap`, zeroed; the collector reclaims what no root reaches, see below).
* `LOC` generators allocate from the **data stack** (`pa_ds_alloc`), a 1 GB lazily mapped region.
  A frame records the data-stack top at entry and at every `enter`; `leave`, a label reached
  by a jump and the return of a routine release to the recorded mark. Names into the data stack
  are valid exactly as long as their environ, which the scope checks guarantee for checked
  programs. A routine that a nonlocal jump enters also keeps the top of its *own* data stack
  (`own` beside the jump buffer): what its own generators have taken, noted behind each of
  them, behind `leave`, where a label releases brackets and behind the call of a module's
  routine, whose storage stays. A label that a jump comes to sets the top to it, so the
  storage of the routines that the jump left is given back at once, also where the label's
  clause has no bracket of its own.
* (X237) A clause of labels whose label a routine text or a unit of a format inside it reaches
  enters two entries of the frame's brackets: an *age entry* (a fresh age, the clause's, which
  the witness of an event routine finds while the clause runs, D74) and over it a *copy entry*
  (the age of the environ around again, which stays the current environ: a local generator in
  the clause belongs to the environ around, RR 5.2.3.2.b). Neither has a mark of the data stack
  (0): `leave` with `a` = 1 takes them off without releasing, and a label that releases brackets
  gives the data stack back to the mark of the outermost bracket it leaves that has one
  (`tests/run/labels_release.a68`). The compiled session ends the brackets of the frames of an
  input that failed or stopped (`pa_x_units_cut`): a prelude cut by a failure left its frame,
  in static storage, at the depth of the brackets it was in.
* The data stack has **two ends** (X81; `rt/c/pa68rt.h`). All of the above is the near end, which
  grows upward and which a collection reads word by word. The elements of a local row that
  is not empty and whose elements hold no pointer (numbers, characters, truth values, and
  structures and unions of such: the collector's rule `pa68_gc_plain`) come from the far end
  (`pa_ds_alloc_plain`), which grows downward from the region's limit and which no collection
  reads. The far end has no marks and nothing releases it. A far block notes its *owner*,
  the place at the near end that names it (the row's descriptor), and lives as long as that
  place is taken: whoever takes from either end first gives up the far blocks whose owners
  lie at or above the near top (`pa_ds_settle`), for the near end was released below them,
  and it cannot have grown past them again without taking. The far blocks are a list,
  newest first, with owners that rise; the word below the limit names the newest. So the
  marks, the releases, the jumps and the regions of constituents and sessions are what
  they were, and a new way to release the near end needs nothing for the far one; a new
  way to *raise* the near top without taking would only keep far blocks longer. What it
  costs: 16 bytes of every region, and 16 bytes for each such row (a routine with a row of
  one character took 64 bytes of data stack a call and takes 80). The C backend's programs
  take everything from the near end (they have no collector).
* **Rows that cannot be had, and rows without elements** (X86). Whoever makes a row from
  bounds or from a count that the program gave asks before any storage is taken, and a row
  that cannot be had is a failure at the maker's node, by the same rules on every engine:
  in a task with its path, and a session goes on.
  *The bounds.* The bounds of a row are any two integers, and a dimension whose upper bound
  is less than its lower one has no elements, however far apart the two lie: `[max int : -
  max int] T` is a row without elements (RR 2.1.3.4.b, c; the MC Test Set's stow08 makes it
  in the last of its turns). A dimension with `u >= l` has `u - l + 1` elements, and that
  number is an integer: `u - l` is `max int - 1` at most. It is asked of every dimension
  that has elements, whatever the others are (`[1 : 0, 0 : max int] T` is refused): the
  length of a dimension is formed by itself, in `ELEMS`, in the strides, in a trim of it.
  A maker that works a bound out yields it exactly: the bounds of a trim are `d` and
  `d + (u - l)` (RR 5.3.2.2.a; `d` the revised lower bound, 1 where none is given), of a
  trim without elements too, which may be asked for with any two integers; the difference
  may be beyond the integers while the bound is not (`max int + (- max int - max int)` is
  `- max int`: stow08's trim, which is made). A generator with a dimension of more
  elements, and a trim whose upper bound is no integer, are the failure `implementation`,
  `a bound, or the number of elements of a dimension, beyond the integers` (`pa_row_dim`,
  `pa_row_elems_exact`; `pa_trim_one`, `pa_trim_up`, `pa_trim_far` in `rt/c/pa68rt.h`: in
  line in both emitters' texts where no step leaves the integers, in integers of 128 bits
  where one does). A dimension that a slice leaves as it is keeps its bounds.
  *No number of elements without a comparison.* So the difference of the bounds of a row
  need not be an integer, and nothing forms a number of elements as `u - l + 1` without
  comparing first: `pa_elems` in the C texts, `ELEMS` in the ALGOL 68 texts of the runtime
  core, the prelude and the library (`tests/tools/lengths-check.py` refuses a new `UPB x -
  LWB x` there, and a whole row trimmed without a comparison first), `extent` in the
  reference interpreter, the flags of the subtraction in the native text. A text that has
  seen that a row has no elements adds nothing to its bounds and does not trim it (its trim
  from 1 has an upper bound only where `1 + (u - l)` is an integer: the prelude's `bytes
  pack` read its string as `a[@1]` and failed on such a text until a second look at this
  slice; it reads it by `ELEMS a` from `LWB a` on. And `associate` made no page for a text
  without characters whose upper bound is not its lower one less one: such a text is to it
  what the text of `1 : 0` is). Until then five places of the native emitter took the sign of `u - l + 1`
  (`ELEMS` of `[max int : - max int]` was 3, of `[max int : min int]` 2; a loop to it ran
  that often; a C function was lent so many elements that are not there; a display of
  such rows), the runtime core's text operators failed on such a text inside the core, the
  library subtracted in thirty places (`find_text` looked at the index `max int`), and the
  trims of such a row had elements over storage for none; the trim of a row `[1 : 4]` from
  `max int` to `min int` was a row `[1 : 2]` lying sixteen bytes before it. A program's
  own `UPB a - LWB a + 1` on such a row wraps as integral arithmetic does (D27), and
  `--check=overflow` reports it: `ELEMS a` is the number. Subscripts are checked as ever:
  no index lies in a dimension without elements.
  *Whoever walks a row counts.* An index that runs from the lower bound of a dimension up
  to its upper bound never gets past `max int`, so the elements of a row are walked by
  their number (`pa_row_offset`; an odometer from 0 to the length of each dimension; a
  count that is decremented in the native text). Two places ran an index up to the bound
  until the second look: the text the C backend writes behind a call of a C function that
  was lent a row of truth values by its name, which never ended for a row that ends at
  `max int` and made bytes behind the row 0 or 1 until the program faulted; and the native
  runtime's selection of a field of every element of a row value (`pa_n_select_row`), whose
  index wrapped and never carried: of a row that is a trim of a wider one the fields of
  other elements came, without a word. (The prelude still walks one past the upper bound
  of a text it writes, reads or associates: a text with characters that ends at `max int`
  is a failure there, `bounds` or `integral overflow`; in the roadmap.)
  *The storage.* The elements of a row lie side by side: as many as the product of the
  lengths of its dimensions (none where a dimension is empty), each of the size of its
  mode. No row has elements of 2^47 bytes or more (`PA_ROW_MAX`: the user address space of
  x86-64 Linux); such a row is the failure `resource exhaustion`, `a row beyond the address
  space`. Asked by a generator (behind its dimensions), for the row a `DPAR FOR` yields
  (`pa_loop_count`; the count is worked out exactly, in unsigned arithmetic, so `FROM -k
  BY k TO k` with k = 2^62 has its three iterations and a loop from `max int` to `- max
  int` none), for a text `n` times (`pa_string_times`, `pa_n_times_room`: before the
  runtime core is asked, whose local row it would be) and for a number laid out in a width
  (`whole`, `fixed`, `float`; `pa_width_room`: the text has as many characters as the
  width's absolute value says, RR 10.3.2.1, and the least integer, which has no absolute
  value among the integers, is such a width: the core, whose `ABS` wraps, gave no text at
  all for it). Until then the sizes wrapped: `[1 : m] INT` with m = 2^61 took 16 bytes and
  every subscript passed the bounds check; two dimensions of 2^32 elements each had no
  element at all; a `DPAR FOR` over 2^61 iterations ran and wrote where no row was.
  The reference interpreter has the rules in its own integers (`row_room`, `trim_up`,
  `loop_room`, `text_times`, `text_width` in `src/engine/interp.a68`), and compares
  subscripts and the bounds of trims with the row's bounds in the language's integers.
  What the questions cost (one worker, one processor, the least of 15 runs, main and this
  tree in turn, on a machine that other agents were using; nanoseconds a call of a routine
  that makes the row or the trim and uses one element): a trim costs what it did, natively
  and through C (of a row value 10.1 and 10.1 natively, 3.2 and 3.2 with the optimiser, 2.8
  and 2.8 through C; with a revised lower bound 10.3 and 10.3, 3.4 and 3.4, 2.8 and 2.8; a
  row of a matrix 11.0 and 10.9, 3.7 and 3.6, 3.4 and 3.4; of a name 28.9 and 28.0, 21.6 and
  21.6, 22.1 and 21.8): with elements its upper bound is a subtraction and an addition
  with one test of the overflow flag (two natively), behind the comparison that the bounds
  check has made, and the exact way stands out of line. A local row costs half a nanosecond
  to a nanosecond more (one table of three builds within one run, on a processor that
  nothing else used: main before the slice; the slice with the short cut of its first
  rounds; as it is): `[1 : 8] INT` 15.4 and 15.8 natively, 12.2 and 12.5 with the optimiser,
  5.1 and 5.2 through C; two dimensions 18.1 and 19.2, 14.5 and 15.5, 6.4 and 6.8; three 21.5
  and 22.2, 17.7 and 18.4, 7.5 and 7.9; four 24.5 and 25.5, 20.5 and 21.2, 8.9 and 9.6; five
  28.0 and 29.1, 23.7 and 24.7, 11.9 and 13.4; seven 41.1 and 40.5, 35.5 and 36.5, 28.1 and
  28.9; elements of 72 bytes 5.9 and 6.0 through C; a heap row 50.1 and 52.4, 45.1 and 45.1,
  52.6 and 52.1. The ordinary row (fewer than 2^15 elements in each dimension, fewer than
  2^23 in all, of fewer than 2^23 bytes each, in any number of dimensions) is asked a
  dimension at a time on the bounds in hand: `pa_row_dim` takes the length into the product
  and says whether both are still ordinary numbers, so the product cannot wrap unseen;
  `pa_row_ordinary` asks the size of an element. Any other row goes the exact way
  (`pa_row_elems_exact`: 3 to 9 ns, more with more dimensions, on rows whose storage costs
  microseconds). While the short cut was for four dimensions at most, a local row of five
  went the exact way and cost 7 to 9 ns more (35.0, 30.9 and 20.5 in the same table; of
  seven 48.8, 44.7 and 37.6): the second look at the slice measured it. The C text has the
  question a dimension a line, as it had its product, so that the C compiler sees through
  bounds it has just written; the native runtime asks it in the loop that reads the bound
  slots. Counting by comparison costs nothing: the native text has a `leaq` where it had an
  `incq` and a `testq`.
  Rows made from rows that exist (copies, variants, the fields of a row of structures,
  straightening, displays) cannot wrap: those rows are in the address space and their
  dimensions obey the rule. Below the rules the allocators refuse what would wrap in them
  (`pa_heap_d`, `pa_ds_alloc`, `pa_ds_alloc_plain`; `pa68_gc_alloc` any block beyond 2^47
  bytes: a heap row of 2^63 bytes ended the collector in a panic of its language runtime): a
  net, not the rules. A row that passes the rules and is too large for the data stack or
  for the memory the system gives is refused by the allocator as before (`the data stack is
  exhausted`, `out of memory`: no position, and the program ends, also a session). Where
  the engines differ: the reference interpreter of the first stage keeps bounds and
  numbers of elements in the 32 bits of its host (a row without elements may have bounds as
  far apart as those reach, and it counts by `extent`), and fails with `implementation`
  (`a bound, a subscript or a count beyond the integers of the host of the reference
  engine`) for what those do not hold; and it makes every row it may make cell by cell.
  With the bounds check switched off (`--check=no-bounds`) a trim outside its row is the
  program's affair, as its elements are. `tests/native/rows_test.c` (the rules against a
  model in integers of 128 bits), `tests/rows/beyond.a68`, `trims.a68`, `flat.a68` and
  `ends.a68` with `tests/tools/rows-check.py` (their tables on six engines; the trims come
  from `tests/tools/trims-gen.py`, a generator with a model in exact integers; `flat.a68`
  is rows without elements whose bounds lie far apart, used as rows are; `ends.a68` rows
  with elements that end at `max int` or begin at the least integer, walked whole),
  `tests/lib/flat_rows.a68` (every routine of the library that takes a row),
  `tests/ffi/flat.a68`, `ends.a68`, `tests/run/fail_row_*.a68`, `fail_bounds_apart.a68`,
  `fail_trim_*.a68`, `tests/repl/rowbeyond.in`, `rowapart.in`.
* Storage starts as the **zero pattern** of its mode (D16): zero bytes, except `CHAR` is a blank
  and a row is `[1 : 0]`; `init_K` functions establish the pattern where it is not all zeros.
* Assignment (`assign_K`, RR 5.2.1.2.b): a non-flexible row name receives the elements of the
  value into its existing storage after a bounds comparison (through a temporary on the data
  stack, since source and destination may overlap); a flexible name receives a fresh copy and a
  new descriptor; structures are assigned field by field; flat values are stored.
* The ghost element (RR 2.1.3.4.c). The Report assigns the elements of a value to *variants of
  some element (possibly a ghost element)* of the old value of a flexible name (Case C; 4.4.2.c):
  so where the elements have bounds of their own, the new elements must have the old ones',
  also while the row is empty. `FLEX [1 : 0] [1 : 3] CHAR lines; lines := "abcd"` is `F-bounds`.
  A mode is *bounded* where an assignation compares a descriptor somewhere inside it: a row
  that is not flexible, or a structure or a flexible row that holds one (`PA_F_BOUNDED` in a
  mode descriptor). A flexible row of bounded elements has the place of one element also while
  it has none: a generator gives that place the bounds of its declarer, and the assignation to
  the name those of the old value (`variant_K`, `pa_variant_d`: the same descriptors all the
  way down, the ghosts included). The assignation builds the new row with the descriptor of
  the value, makes every element a variant of the first place of the old row (an element, or
  the ghost) and assigns the value's element to it; a value without elements leaves the ghost
  as it was. The copy of a value gives such a row a place with the zero pattern (no bounds
  known: whatever is assigned there is taken), so that the first place of a row a name refers
  to can be read however the row came there. A row that is not flexible needs no ghost: it
  never gets an element. The new row is built aside and the name made to refer to it when
  every element has been assigned: an assignation that is refused leaves the name as it was
  (a session shows it; `tests/repl/flexghost.in`). Where the bounds are not checked
  (`--check=no-bounds`) the value replaces the old one as a whole, as before. Strings and rows
  of strings are not bounded and are assigned as they were. The rule "bounded" is one routine
  (`compares_bounds` in `src/sema/modes.a68`) for the reference interpreter, the two emitters
  and the optimiser, which keeps a flexible variable in a slot only where an assignation to it
  is a plain store. The reference interpreter gives a row without elements a cell for its
  ghost in the same places (`put_ghost`, `ghost_cell`, `variant_value`).
  `tests/run/flex_ghost.a68`, `fail_flex_*.a68`.

## The heap and the collector

The heap behind `pa_heap` is the collector's (`rt/sys/src/gc.rs`, decisions D34 and D35): a nonmoving
mark-sweep over spans of 256 KiB holding blocks of one size class (16 bytes to 32 KiB), larger blocks in
spans of their own. A block of 4 MiB or more is mapped from the system directly: its pages come zeroed and
exist once they are touched, by whoever writes them first (the participants of a long copy, the workers of a
`DPAR FOR`), where the allocator's own zeroing had one thread write every byte before the program did; it
asks for huge pages and its pages go back to the system when the block is released (`tests/gc/large.a68`).
Spans and the large blocks below 4 MiB lie in arenas that are mapped from the system (X97; `doc/native.md`, "Where
the heap's memory comes from"): zero pages, of which one exists once it is written. A block is cleared when it
is handed out only where it, or the granule of 256 KiB under it, has been used before; a block that nobody has
had is written to then, a zero a page, where it is of a size class (up to 32 KiB) or holds pointers (the
collector will read it), and a large block of plain values is left as the system gave it. What a collection
frees is kept for the blocks that follow; what stays idle, and what lies in pieces that hold nothing of what
the program asks for, is given back to the system, and counts as zero pages only where the system says that it
took it (a page that foreign code has locked stays the collector's to clear). Whichever way a block's memory
came, every byte of it that was asked for is zero when it is handed out (`tests/native/fresh_test.c`); the
bytes between what was asked for and the block's capacity are not promised.
Every block starts with a 16-byte header naming its layout: `RAW` (no pointers:
characters, bytes), `WORDS` (every aligned word may be a pointer), or a mode descriptor
(`rt/c/pa68desc.h`) with a count of values. `pa_heap (n)` allocates `WORDS` (the C backend's code and
the untyped sites of the runtime), `pa_heap_raw (n)` `RAW`, `pa_heap_d (desc, count, size)` typed
storage; `pa_new_row1 (n, es)` is `RAW` below an element size of 8. A two-level span map finds the block
of any interior address, so names into rows and structures need nothing special.

Allocation never collects. The allocator raises `pa_gc_pending` when the bytes allocated since the last
collection reach the threshold (16 MiB or the live bytes after the last collection, whichever is larger),
and natively compiled code polls the flag before every instruction that may allocate (`heap`, `deref`,
`assign`, `display`, `rowed`, `select`, `slice`, `widen`, `straighten`, `splice`, `snapshot`, `async`,
`dpar`, `dpar for`, `hole`, `capture`): at such a safepoint every live value of the routine is in its frame slot.
The roots are the active native frames through a dynamic chain (`pa_gc_frame_top`; a frame's caller at
offset 24 and its frame map at 32, a table of slots whose mode may hold a pointer with their
descriptors, and the scratch areas as words; the frame's static link too, which is a block of the heap
when the routine runs over a frozen environment), the module and program frames through the emitted table
`pa_native_globals`, the near end of every data stack as words, and registered ranges (`pa68_gc_root_range`: the runtime's
file buffers and the module frames of the runtime core). The runtime core never holds the only
reference to a heap block across a call into compiled code; `PA68_GC=stress` collects after every
allocation to find violations, `PA68_GC=verbose` reports every collection and the peak heap at exit
(and how much of the system's memory is mapped in arenas, kept free and was given back), `PA68_GC=poison` fills
what a collection frees and what it gives back to the system, and checks the collector's account of its free
memory at every collection, so that a block handed out again without being cleared, or taken for zero pages
where the system did not take it, is a wrong result or a fault (the check's stress runs have it on),
`PA68_GC=off` never collects, `PA68_GC=sites` reports at exit the bytes and blocks allocated per layout (a
descriptor's mode spelling, or raw and word blocks) by block size, the yardstick of the allocation work of X5b
(`plan/x5b_design.md`: the compiler's own run on itself went from 17 GB to 6 GB), `PA68_GC=growth=N` sets the allowance between collections to N live heaps
(two by default: measured on the compiler, half the collections of one for a fifth more peak memory). Programs of the C backend never poll, so their heap is never reclaimed. Every frame has the same head on both compiled
engines (X123): the static link at 0, the frame's age at 8, its bracket depth at 16, the dynamic link at 24 and
the frame map at 32 (two words the C frames leave unread), the ages of its brackets from 40 on and the marks of
the data stack behind them: the check of an event routine (D74, `doc/transput.md`) reads the ages of a frame
without knowing its routine.

## Frames and routines

Every IR routine `r` becomes `static RET rN(pa_frame *link, params...)` with a frame structure
`struct fN { pa_frame hdr; int32_t d; char *marks[]; int64_t envs[]; [jmp_buf jb;] slots... }`.
The frame of an activation (routine texts, deterministic bodies, PAR constituents) lives on the
C stack; the frames of the prelude modules and of the program are globals, so module-level names
and routine values are the program's globals. `hdr.link` is the static link to the frame the
routine value was created in; `ld depth slot` becomes a chain of links with a cast to the frame
type of the routine `depth` levels up, or `(&gN)` where that routine's frame is a global (M3b: the chain is walked over
activations only, and the link of a global frame is read by nothing). `hdr.env` is the frame's environ age; `enter` pushes a
nested environ (`envs[d]`) and a data-stack mark; the current environ is `PA_CURENV`.

A routine value is `{ (pa_code)rN, fp, fp->hdr.env }`; a call casts `fn` to the function type
derived from the PROC mode and passes `env` as the link. The frozen environment of a pure routine
(`capture`) is a `struct fN` of its capture routine allocated with `pa_heap`: `hdr.link` the frame of
the program or module, `hdr.env` the scope, the slots the captured values; the capture routine has a
frame structure and no function. Arguments and results are passed by
value in their C representation (rows as descriptors).

The C text is produced in four parts (X9, `plan/x_design.md`): a head (types, frames, prototypes,
denotations, thunks), the straightening helpers generated on demand, the routines, and a tail
(`pa68rt_init` and the exports of the runtime core, or `main`). Every routine is emitted into a
chunk of its own (its text and the helpers it asked for, as named records) by a `PURE PROC` under
a deterministic loop (`[] Chunk chunks = DPAR FOR r TO nr DO emit_chunk (r) OD`), and the chunks
are joined in routine order with one copy of each helper name. The mode table is closed before the
loop (the name modes straightening asks for, the deflexed modes) and read only through value rows
and pure routines; the runtime runs the bodies in parallel once it has workers (R0).

Non-local jumps (`jump depth label`) `longjmp` to the target frame's `jb`; a routine with jump
targets starts with `setjmp` and dispatches on the label. A value register that is assigned
before such a label and used behind it is declared `volatile`: it is what the routine had in hand
before the jump (the name an assignation waits with, an operand, a parameter before the last), and
a register that is not volatile is indeterminate after a `longjmp`. Every other register of the
routine is an ordinary C variable (`tests/tools/held-check.py` works the rule out from the text and
compares both ways). `stop` jumps to the postlude in `main`.

## Holes

The standard prelude's routines are holes (`NEST PA68 "name"`). The backend expands a hole in
one of three ways: **inline** C (arithmetic with overflow failures, comparisons, bits, complex,
mathematics, environment enquiries, semaphores, the GNU POSIX names through `pa_h_*` functions
of the ABI text), a **runtime core** call `pa68rt_<name without spaces>(args)` for `whole`,
`fixed`, `float` and the string operations through `pa68rt_stringcompare/stringplus/
stringtimes/charinstring/stringinstring` (transput is prelude text, not holes); a hole with neither form is a failure of class `implementation` when
elaborated. The runtime core exports the top-level routines of its module under exactly these
names (identifier text without spaces), with C signatures derived from their modes, so a
runtime routine must be declared with the hole's parameter and result modes.

## C functions

A hole `NEST C "symbol"` of a routine's mode (`spec/foreign_interface.md` §2.2) is a routine of the program like any
other, a child of its unit with the primal scope, whose body is one `foreign` instruction on its parameters; a call
of an identifier declared as such a hole is that instruction in place. The values of the mappable modes have their C
representation already (`int8_t` to `int64_t`, `uint8_t` to `uint64_t`, `float`, `double`, `pa_bool`, `pa_char`), so
the instruction is a plain call:

```c
extern double pa_f_27341(double, int32_t) __asm__("ldexp");
double v27341 = pa_f_27341(v27339, v27340);
```

The declaration stands where the call is, under a name of its own; the assembler label binds it to the function's
symbol. So it cannot clash with a declaration of the symbol in a header, and the C compiler knows no builtin by the
declared name: the call is the library's function, never a constant folded at compile time
(`spec/foreign_interface.md` §8). A `BOOL` result is `!= 0` of the C value. An integral parameter narrower than a
register is declared by the register (`int64_t`, `uint64_t`): the C compiler would extend the argument to 32 bits
only, the native backend and the interpreter fill the register, and a callee that reads more than its
parameter's type sees the same from all three. The 128-bit integers are `__int128`, `LONG REAL` is `long double`.
The native backend writes the same call with its own calling sequence (`doc/native.md`); the reference
interpreter has neither declaration nor sequence and goes through the generic caller `rt/c/pa68ffi.c`: the
function found by `dlsym`, the arguments handed over one by one (six integer registers, eight real ones,
thirty-two words on the stack; a 128-bit integer in two registers or whole on the stack, a long double on the
stack, both at an alignment of sixteen), the call made through one function type that takes them all. The
interpreter reaches the caller through holes of its own (`src/sysio/foreigncalls.a68`), whose modes are the
platform's word and binary64 only: a long double crosses as a double when a double holds it, else as its sign,
the two halves of its significand and its exponent, exactly in both directions.

An argument that goes to the stack lies there as the platform's convention has it: a 128-bit integer, a long
double and a structure that holds one are aligned at sixteen bytes, so after an odd number of stack words a word is
left out before them. The native backend follows this on both sides of every call, its own routines included (the
call sequence and the prologue that takes the parameters), since the runtime core is C and C functions are called
directly; until the review of the foreign interface it packed stack arguments word by word, which two routines of
the language never noticed and a C function did. The truth values a function may have written (through a name of
a `BOOL`, into a row of them behind a name) are made one or zero after the call by both compiled engines.

**The bytes that are no value (X100, decision D72).** A C function sees zeros in the padding of a structure and in
the six bytes of a `long double` behind its ten, in everything it is given at a call (`spec/foreign_interface.md`
§3.1). One rule says which bytes those are, `c_value_bytes` in `src/backend/cabi.a68` (a structure is walked field by
field, a long double has ten bytes of value, every other scalar all of its own); both emitters make a table of the
runs for the modes their text gives to C functions, before the routines are written. Where the zeros are written,
and what each way costs a call (the least of five runs, natively / through C, on a machine with other work beside):

| what the function is given | where the zeros are written | before | after |
|---|---|---|---|
| a structure of 16 bytes with padding, by value | natively a mask for each eightbyte that has such bytes, as it is loaded into its register (`movabsq`, `andq`; a float with padding behind it by `movss`); in C a copy whose runs are cleared | 3.5 / 1.5 ns | 3.3 / 9.2 ns |
| the same behind a name | the runtime, in place: `pa_x_c_pad` | 3.2 / 1.5 ns | 4.6 / 3.4 ns |
| a long real by value | the six bytes of the copy on the stack; in C the copy is a structure of the long double | 5.2 / 3.7 ns | 5.4 / 19.3 ns |
| a long real behind a name | `pa_x_c_pad` | 3.1 / 3.7 ns | 4.9 / 4.3 ns |
| a row of 1000 long reals behind a name | `pa_x_c_pad_row`, every element | 6 / 5 ns | 0.24 / 0.42 µs |
| a row of 10^6 long reals behind a name | the same | 6 / 5 µs | 0.21 / 0.40 ms |
| 16 bytes without padding (the control) | nothing: the text is the one it was | 3.3 / 1.5 ns | 3.3 / 1.5 ns |

A structure in memory and whatever goes beyond the registers has the runs cleared in the copy on the stack. The
runtime's passes (`rt/c/pa68par.c`) look first and write only where a byte is not zero, so that storage which is
clean is never written: the bodies of a parallel loop may be reading the row, and a C function on a helper thread
the same storage. One run of at most eight bytes an element (a long real, a structure with one gap) is two loads
that overlap and a test: 0.22 to 0.45 ns an element, clean or stained; several runs or a longer one 1 to 2 ns
clean and 4 to 8 stained. Through C a value with such bytes by value pays a call of the runtime for its copy
(the table's two rows by value: eight nanoseconds for a structure of sixteen bytes, sixteen for a long real). Whose the storage is,
is asked before anything is written: a name of a newer scope than the primal one refers to a variable of the
program; a name of the primal scope is the program's where it lies in a block of the collector's heap or on
the data stack that holds the variables of the modules elaborated once (the main thread's; a session's for
its inputs), and is not written otherwise: an object of a C library, which may be a constant, and storage
that a C function handed out, also behind a row that was made of such a name. The collector is asked without a
lock (`pa68_gc_in_use`; the loader, asked at first, has one lock for every thread and took 60 ns a call from
four workers on): a structure behind a name of the heap costs 7.1 ns natively and 5.5 through C a call where it cost 3.0 and 1.5, one element
of a heap row through an identity 7.3 ns natively and 5.7 through C for 3.2 and 1.8, and the bodies of a parallel loop pay 1.5 to 1.8 times a
variable's name for a name of the heap at 1, 4, 16 and 64 workers (`tests/tools/rowpass-check.py` bounds it). Before a call that may wait the pass stands before `blocking begin`, and so do the copies of
row values that are not fresh for the call (D83, `fresh_for_call` in `src/ir/ir.a68`) and, through C, the runtime's copies of values (X153): between the two holes the
text has the one call and nothing of the runtime (`tests/tools/waits-check.py` reads the native and the C text, `cpad-check.py`); the copies
are given back behind `blocking end`. An object of C's that the program assigns by its identifier or a selection from it
(`spec/foreign_interface.md` §2.1) has those bytes made zeros behind the assignation (`c-clean`, `pa_x_c_pad_object`):
The price where it applies is a call of the runtime behind the assignation: 1.5 ns natively and 1.1 ns through C for a structure of sixteen bytes, 1.4 ns natively and 2.8 ns through C for a long real (10^7 assignations, X153); every other store is the text it was. The C text has the copy
of a value made and cleared by the runtime (`pa_x_c_value`) and hands that over: a structure of more than
sixteen bytes as an array of bytes of its size and alignment, a long double as a structure of itself. Cleared
in the C text itself the copy was not safe: no C standard says that a compiler hands a variable over as it
lies, and with the optimiser the system's took a structure in memory from the variable the copy was made
from, and copied a long double field with its sixteen bytes behind the clearing, in two generated programs of
480 (`tests/tools/cpad-check.py` reads the forms; `tests/ffi/padding.a68` fails where a byte comes through).
Nothing is in `rt/c/pa68rt.h` for all this, which every C text carries: a program without such a parameter is the
same text, native and C, byte for byte (`cpad-check.py` reads that no line for it stands in such a call).

The row behind the name of one of its elements (C's array through its first element, `c (row[1], n)`): the
lowering writes `lend-row` before the call (`doc/ir.md`), and both emitters make of it a call of
`pa_x_c_pad_around`, which walks every element of a row of any number of dimensions. The price is a pass over the
row at every such call: 0.24 µs for a row of 1000 padded structures, 0.21 ms for 10^6 (5 ns and 5 µs before), and a
loop that gives each element of a long row to a function so is quadratic (10^5 elements: 2.2 s on top, measured). The way
out is the same distinction on every engine, the lowering's (X153: the reference engine reads the mark): a name
through an identity (`REF S e = row[i]; c (e)`) is one element, 5.2 ns natively, 3.3 through C a call
(`tests/tools/rowpass-check.py` counts both and bounds them), also under `pa68run --opt`.

A name and a row lend storage to the function for the call (`spec/foreign_interface.md` §4.1). A name is its pointer
word: `(M *)v.p` in C, the first word of the name natively. A row is three arguments: `(M *)(d.data + d.off)`, the
number of elements `d.up[0] - d.lw[0] + 1` (none when that is negative) and the stride in elements `d.st[0] /
sizeof(M)` (the descriptor keeps it in bytes); a row behind a name is read through the name, and behind the nil
name it is a null pointer, no elements and the stride one. The native backend works the three words out on the
machine stack before it loads the arguments (the division needs registers the arguments travel in), and its call
sequence takes such operands as `@n`, n bytes above the stack pointer as the foreign call left it. The interpreter
lays names and rows out in storage of the generic caller (`pa_x_ffi_storage`, `put` and `get` by C type) and takes
them back after the call; `spec/foreign_interface.md` §12 says which cells share a place there.

A structure all of whose fields have C types is the C `struct` of them (`spec/foreign_interface.md` §3.1) and
goes by value both ways. In C that is the backend's own structure type `sN`, which has C's layout because it is
one. The native backend passes and returns it by the System V classification, which it applies to its own
routines anyway; the layout and the classification are the module `CABI` (`src/backend/cabi.a68`: `c_size_of`,
`c_align_of`, `field_offset`, `classify`), one text for the native emitter and for the reference interpreter. Two
things had to become the convention's for C's sake. The second eightbyte of a result comes in the next register of
its own class (`%rax`, `%rdx`; `%xmm0`, `%xmm1`), so an integer behind a real is in `%rax` and a real behind an
integer in `%xmm0` (the backend had `%rdx` and `%xmm1`, and for structures of twelve bytes the returning routine
and its caller did not even agree: X53). And a structure that is one long double, however deep, is a result on
the x87 stack, while as an argument it lies in memory like everything with a long double in it. The truth values
inside a structure that a function yields or writes behind a name are made one or zero after the call, as single
ones are.

The interpreter keeps a structure as cells. It lays one out in storage of the generic caller at the offsets
`field_offset` gives and hands it over with its two classes (`pa_x_ffi_aggregate`: into the registers of the
classes when each eightbyte finds one, else whole onto the stack, at a multiple of sixteen when its alignment is
that). A result in registers comes through one of four function types, by the pair of registers its eightbytes are
in (`pa_x_ffi_call_aggregate`); a result in memory through the storage whose address the interpreter hands over as
the first integral argument; a lone long double through the call for a long double. What a call lends is a list of
things, each a run of cells of one mode (the elements of a row, the structures of the row around a name, the one
cell behind a name): the largest is lent first, a structure before a field as large as itself, and a thing whose
cells all lie in lent storage at equal distances gets none of its own, its stride being that distance.

A C object (`spec/foreign_interface.md` §2.1) is one instruction, `foreign-object`: its name or, with `b` = 1, its
value now. In C the object is declared where it is used, `extern M pa_o_N __asm__ ("symbol");`, and the name is
`{&pa_o_N, 0}`: the address with the primal scope. The native backend takes the address through the global offset
table (`symbol@GOTPCREL`), which also serves an input of a session. A value read by a hole has its truth values
made one or zero, as a function's result has. The reference interpreter cannot point into C's memory with a
cell: it keeps a table of the objects a process has taken (the cells of each, with the address, the bytes and
the kind and size of the C type of every scalar: no mode of a compilation, since the table outlives one in a
session), writes every scalar to its object before the call of a C function and reads every one back after it.
The table is the process's, not a run's: the first version had it in the run, and a session, which runs the
interpreter anew for every input, made a second cell for the same object in the next input
(`tests/repl/objects.in` found it).

The libraries of `PR link "name" PR` (`spec/foreign_interface.md` §7): `pa68c` writes a line for each at the
head of its text (`# pa68 link: name` in assembly, `/* pa68 link: name */` in C), `pa68nc` and `pa68cc` read the
lines and put `-lname` behind the runtime's libraries, with the `-L` directories they were given; the interpreter
and the interactive engine load `libname.so` before the program runs (`load_foreign_libraries` in `interp.a68`).

Not built: the native emitter clears the padding of a structure copied to the stack for a C function by narrow stores
behind the copy, and the callee's load of the whole word waits for them; a loop of calls with a structure of 40 bytes
is 21 % faster where the word is copied through a mask and stored once.

### Callbacks (X215; `spec/foreign_interface.md` §4.4, D120)

A routine argument of a C call is the instruction `callback` (61: the routine, its pending value from the hole's pending
part) before the call, whose value's first word is the C function pointer: `pa_x_cb_for_call (routine, adapter, bridged,
pending, size)` takes a record of the thread's (`pa_cb_record` in `pa68rt.h`: the routine at 0, the adapter at 24, the
pending value at 32) and a stub (`rt/c/pa68ffi.c`): sixteen bytes `lea slot(%rip), %r10; jmp *8(%r10)` in a page of
code that is written while it is not executable and never again, the slot (record, entry) in the page behind it.
Behind the call `pa_x_cb_end` ends every stub of the call (its slot leads to `pa_x_stub_expired`: status 70 and the
diagnostic), and the emitted text tests the thread-local `pa_cb_pend` and goes to `pa_x_cb_resume` where an outcome
waits; behind `blocking end` where the call stands in a bracket. Ended stubs are taken again by their thread in the
order they ended, behind 1024 others. The records of trampolines that live are roots of the collector (`cb_mark`).

The adapter of a signature (native: `pa_cbaN` beside the task thunks, `emit_cb_adapter` in `amdsysv.a68`; through C:
`static R pa_cbaN (...)` before the routines, reached through `pa_cb_bridge`, which puts the record into
`pa_cb_current`) keeps every callee-saved register of the C caller (`r15` too: a landing comes from code that ran on
other frames), takes the arguments as C gives them (a name as a pointer, a truth value made 0 or 1, also as a field of
a structure passed by value), opens a
boundary (`pa_cb_bound` on its frame; `pa_x_cb_enter` fills it: the data stack's and the chain's tops, the innermost
group, the task, the fiber, a fresh age for the names C gives; a record of a call names the task, fiber and worker that
made it, and a call of it from another ends the process with status 70), calls the routine with its static link and gives the
result back by its class, the bytes of a structure that are no value as zeros (D72: natively the adapter clears them,
through C the runtime's `pa_x_c_value`, as for arguments; the reference engine's block begins as zeros). A jump whose target is no frame of the callback (`pa_x_jump`), a failure (`raise_failure`), a
stop (`pa_x_before_stop`) of the boundary's task land at the innermost boundary (`cb_land`: the state back to the
boundary's; native: the stack and frame pointers and the landing label the adapter wrote; through C
`__builtin_longjmp`), the outcome waits in `cb_waiting` (D120's "the first one wins" holds by construction: while it waits no PA/68 code of
the thread runs), and the adapter yields the record's pending
value; every callback entered while one waits yields its pending value at once. The polls of a callback are no
cancellation points of its task (`cancellation_point`). The main thread inside a call marked `BLOCKING` made in place is
parked; the boundary unparks it for the callback.

A durable trampoline (X215c: the intrinsic `callback`, `io_callback` with the routine's mode in c and the mode `FOREIGN`)
is a record of the same kind made by `pa_x_cb_durable`, which keeps beside the routine the witness of its environ as an
event routine's (`pa_x_event_witness`, D74) and whether the routine is pure; `pa_x_cb_enter` asks both at every call
through it and marks the boundary (`doom`: 1 the environ has ended, 2 an impure routine on a task), and the adapter
then fails at once where the boundary is open (`pa_x_cb_doom`: `F-scope` or `F-implementation`, held as every failure
in a callback). `release callback` (`io_callback` with c = -1) is `pa_x_cb_release`: the handle must be a stub of the
runtime's pages (`pa_x_stub_owned`, a list of the pages under the stubs' lock) whose record is durable and its own.
An ended record keeps its routine (`CB_ENDED`, `CB_RELEASED`; the collector marks it) until 1024 others of its thread have
ended after it (`cb_retired`), the length of the stubs' quarantine: a call that read the record from its stub before the
stub ended runs the routine it called, never another trampoline's, and a released durable one still has its environ
asked: the stub's slot keeps naming the record until the stub is given out again, and a request of a thread the runtime
does not know holds its record (`holds`, taken in `pa_x_cb_enter`, given back by `pa_x_cb_ask`), which goes behind the
other ended ones again while it is held. The stub of a durable trampoline ends for good (`pa_x_stub_retire`): no later
trampoline has its address, which is all a `FOREIGN` value holds; the pages of stubs grow by two for every 256 such
trampolines, and where the system refuses a mapping the program ends with `F-resource-exhaustion` (`cb_no_stub`, status
71; the reference engine likewise).

Callbacks of other threads (X215d). `pa_x_cb_enter` on a thread the runtime does not know yields 2, and the adapter hands
the main thread a request (`pa_x_cb_request`: a queue in `rt/c/pa68ffi.c`, the asking thread waits, spinning 20 us first)
whose work is the adapter's *inner part* (`pa_cbiN`: the same call with the adapter's frame, natively in `r12`; through C
a structure of the arguments); `pa_x_cb_served` asks a durable one's witness and gives the names' scope. The main thread
takes the requests at the user task's polls (`cb_due`, set with the request under the pool's lock, raises `pa_gc_pending`
while the main thread can serve, `main_serves`; a poll that cannot serve lets the flag down, and the main thread raises it
again where it can: the end of a task it ran, the start of a session's input; `pa_x_stop_world`, `pa_x_cancel_poll`),
at its joins and awaits, in the idle context of the fibers, and runs each as a fiber of no clause (path `callback`,
`served`): a jump out of it is `F-scope`, its failure the program's; what it wrote is written out before it answers. A
served fiber that is runnable and does not run owes the next poll a look (`load_context`, the raise of a semaphore, a
call come home), and a poll switches to served fibers only (`served_after`). A session's input that fails or stops
answers its served requests, and those that come until its calls are back, without running them (`cb_answer_left`,
`cb_unrun_all`; `pa_x_cb_ask` yields 0 and the adapter gives the pending value), and ends its constituents that are inside
callbacks first (`cb_left_inside`: `cut_from`). A call marked `BLOCKING` that the root fiber makes
while a trampoline lives (`cb_live`) goes to a helper, as a constituent's does. On a helper, `pa_x_cb_enter` brings the
fiber home (`cb_come_home`: the helper waits, held) and `pa_x_cb_leave` gives it back to the same helper (`cb_go_back`).
A fiber's waiting outcome (`pa_cb_pend`, `cb_waiting`) is saved and loaded with its context. A sibling's jump that leaves
a fiber inside a callback cuts it (`cut_from`, `cut_check`, `CB_CUT`): it runs again where it was suspended, lands at its
boundaries one by one, and ends behind its C functions' returns (`cut_end`); the jumper waits. While a durable trampoline
lives (`cb_durable_live`) neither a halted user task nor a clause of halted constituents is a deadlock. The reference
interpreter has a queue of its own (a stage-1 interpreter has both): its generic entry queues a callback of another
thread, or of the thread of one of its calls that is out, and `served_in` runs it as a fresh task (path `callback`), or,
for a call that is out, as a nested run of the calling task with a record of its own, whose held outcome waits in the
call's record (`PendingCall`, which names the depth of its call: a call made inside a callback of a call that is out is a
call of its own); the user task's call that may wait goes out while trampolines live. Its witness of a durable one is
asked in the task that made it; requests wait for a run's polls and waits (the start of a run answers none), and the
count of durable trampolines is the session's.

The reference interpreter makes a record of `rt/c/pa68ffi.c` (`ffi_cb`: the classes, sizes and alignments of the
parameters and the result, as CABI classifies them) and a stub that leads to `pa_x_ffi_cb_entry`, which saves every
argument register and the address of the stack's arguments; `pa_x_ffi_cb_dispatch` lays the parameters out in a block
as C gave them and comes into the interpreter through the entry of the call that is out on the thread (FOREIGNCALLS
hands `callback_in` of `interp.a68` with every call: a function pointer at stage 0, a trampoline for the call from stage
1 on). The routine runs as a nested run of the calling task on an act marked -1 (its return is the callback's: the
state `ts_cb_back`); a jump to a frame at or below the act of the call waits (`ts_cb_held`, `jump_task`); the storage
the calls out lend to be written is exchanged with C at a callback's entry and exit (`objects_from_c`, `objects_to_c`
over the `away` tables), and a name C gives is a cell of C's storage of the callback's environ, exchanged likewise.
The interpreter's table of trampolines (`cb_*`) is the process's, as the C objects' and the descriptors' are: a
durable one outlives the input of a session that made it, so its entry keeps the mode of its routine with the run
whose mode table numbers it (`cb_era`), and a later run reads that mode as the mode of its own table that is that
mode (`cb_mode_now`, through `mode_of_era`, as for a united value: X128, X233); the classes, sizes and alignments
of its parameters are the record's, made once.

## Checks

The unit defines its check set (observability O-4.1) before the ABI text: `PA_CHECK_BOUNDS`
(subscripts, trims and the bounds comparison of a row assignation, default 1) and
`PA_CHECK_OVERFLOW` (default 0: `pa_add`, `pa_sub`, `pa_mul`, `pa_neg_i`, `pa_abs_i` and
`pa_over` yield the two's complement wrap-around, D27, `pa_fit_i`, `pa_wfit_i` the low bits of a
value narrowed to a shorter size, and `pa_entier`, `pa_round`, `pa_wentier`, `pa_wround` those of an
integer beyond the result's size, 0 for an infinity and a NaN, X187; under the check a wrap is a failure of class
`integral overflow`) and `PA_CHECK_REAL` (default 1, the manifest's `trap`: `pa_rchk`, `pa_lrchk` and
`pa_fit_f` wrap every real result and fail with class `real exception` when it is infinite or NaN,
`pa_div` and the checked functions fail on their invalid arguments; 0 propagates infinities and NaNs,
D37; `doc/floating.md`). `pa68c --check=LIST` sets them, the pragmat `PR real exceptions ieee PR` clears
the real check; the runtime core is compiled with the defaults. `pa_round` rounds halfway cases away
from zero (D26).

## Strings

A `STRING` is a `FLEX [] CHAR` row: a `pa_row1` descriptor over element storage of 4-byte characters, copied on
dereference. Denotations are static (the characters in read-only data, the instruction copies a descriptor).
`s +:= t` and `s +:= c` go through `pa_string_append`/`pa_string_append_char` (`pa_x_…` natively): the name's
storage grows in place while the block has room (`pa68_gc_capacity`, the class size less the header), from
lower bound 1 with contiguous storage at the block start, otherwise a block of twice the needed size replaces
it; the result has the bounds of `s + t`. This is unobservable because a flexible name owns its storage and
the only other descriptors over it are transient names (spec 2.2). `+`, `*` and `PLUSTO` build fresh rows.

The runtime core's text routines cost more than C's: a comparison of two strings takes 52 ns where a C routine takes
25, and a concatenation a quarter more than it need.

## Failures and tasks

`pa_fail(class, node, message)` formats the failure outcome in the observability form
(`unit:line:column: error F-class: message in task path`) and raises it through `pa_x_raise_text`: in the
user task the runtime flushes standard output, writes the text and exits with the status of the class
(O-3.4: 70 implementation, 71 resource exhaustion, 72 deadlock, 1 otherwise); in a task it records the
outcome (`pa_failure`: status and text) in the task and unwinds to the worker's task entry. Positions
come from a sorted node table the backend emits (`pa_pos`, a thread-local buffer).

A machine stack that runs out is the failure `resource exhaustion` too (manifest 10), raised from a signal
handler (`stack_fault` in `rt/c/pa68par.c`, installed by `pa_x_pool_init`): every thread that runs compiled
code has an alternate stack for it. A fault is the end of a stack only where it lies in the guard of the stack
in use, the stack the stack pointer lies in (X203): the main thread's, whose end the runtime asks of the system
when it starts (`pthread_getattr_np`, from the limit of the stack; its guard is the kernel's gap of 1 MiB on
either side of that end, since a mapping that lies below the end closer than the gap ends the stack up to a gap
above it), a worker's, asked when the worker starts (the guard of 1 MiB below it), or the stack of the fiber
that runs a parallel constituent (its first mebibyte). A helper thread that runs a constituent's call of C
(F6b-2) runs it on the fiber's stack. Where the main thread's stack has no limit there is no end to ask, and
the test of before X203 stays there: a fault from a page below the stack pointer to a mebibyte above it. The
handler ends the whole program through `pa68_sys_exit_now`: the standard output is flushed unless the thread
was inside an output call, the text `pa68: error F-resource-exhaustion: the stack is exhausted` is written
(`the stack of a parallel constituent is exhausted` on a fiber's stack) and the status is 71; no position is
known, and nothing else of an orderly end is done (the thread may hold any lock). A fault anywhere else, a
protected page just above a stack or above the stack pointer among them, is left to the system (before X203
any fault up to a mebibyte above the stack pointer was taken for the end). No frame steps over a guard: the
native code takes a frame, a task's frame or the stack arguments of a call of more than 64 KiB page by page
from the top down (`doc/native.md`, "A frame larger than the margin"), and the C compiler does as much for the
C path and the runtime (`-fstack-clash-protection`, on by default in the system's compiler). Memory the system
refuses to the system layer's own tables (the collector's maps and mark stack) is reported by its allocator
(`Checked` in `rt/sys/src/lib.rs`) as the same failure.

In a task (X203b, D115) the end of a stack is the task's failure wherever the runtime can unwind the task safely
(`may_unwind` in `rt/c/pa68par.c`): the faulting instruction lies in the program's compiled code (the ranges that
every native object and every program compiled through C register from their `.init_array`: `pa_x_code_ranges`);
the thread does not hold the pool's lock (`pool_locks`, counted by `lock`); the task has begun no group it has not
joined (`open_group`: the group's units write into its frames); and there is an entry to go to, the task's
(`run_task`) or, in a compiled session, the input's (`run_entry` in `rt/c/pa68jit.c`, on the main thread, while an
input runs). Before it jumps the handler gives back the park of a call that may wait where the main thread had made
one (`unpark_call`: a collection reads the frames the park published, and they still stand) and unblocks SIGSEGV
(the handler's mask stays across the jump, and the landing's first push may lie on the page that ended); the landing
(`stack_landing`) gives the dead part of the stack back (`madvise`), and the failure is
`pa68: error F-resource-exhaustion: the stack is exhausted in task PATH` (the constituent's words where the stack is
a fiber's). `run_task` completes it as any failure: selected by the least failing index (Foundation 5.11.2),
propagated by `AWAIT` with its note (5.11.3), dropped where nobody observes the task (5.10, D114); a compiled
session's input fails and the session goes on. The floating-point state needs nothing: the kernel hands a signal
handler a clean one, and the jump keeps it.

The last 16 KiB of every stack are the runtime's (`STACK_ROOM`, `room_check`): a poll (`pa_x_cancel_poll` through
C, `pa_x_collect` natively), an `AWAIT`, the begin of a group (`pa_x_group_begin`: its units run in place at the
spawn and the join) or a parallel loop (`pa_x_dpar_for`: the creator runs the first chunk) entered with less left on
the stack in use is that stack's end, the task's failure as above; where nothing can be unwound (the user task of a
program, a group open) the program's end with the handler's line. So what the runtime does below such an entry (a
collection, a task run in place on the same stack, its landing and its completion) never meets the end, and a task
never begins without the room its landing needs. The room is counted from where the stack truly ends: for the main
thread the end the system's map of the process gives (`main_stack_bounds`: the limit's end, or the kernel's gap
above an accessible mapping that lies closer), for a worker its guard, for a constituent its own. Where the handler
cannot unwind (code of the runtime, of the C library or of a foreign library may hold any lock or leave a structure
half made; a group open; a helper thread; no task) the program ends as before, with the line without a path, and
allocates nothing on the way (`pa68_sys_exit_now` writes the held lines by the system's write: the thread may have
been inside the allocator); in the user task and in a constituent of a `PAR` on the main thread (Report code, 8.8)
the line names the task path, as the reference interpreter writes it (`in task main`, `in task main/PAR@...[k]`).
An `AWAIT` that a failure passes again in a row (a recursion through futures) is one note with a count,
`(N times)`, on every engine, and a task path longer than 2000 characters is written as its first 2000 and `...`
(`PA_PATH_CUT` in `rt/c/pa68rt.h`, `task_path` in `src/engine/interp.a68`).

Tasks are the runtime's (`rt/c/pa68par.c`, WP R0, `plan/r0_design.md`); the emitted code builds the
arguments and calls it:

- `DPAR`: `pa_x_group_begin("DPAR", node, n)` opens the join; every unit is `pa_x_spawn(group, thunk,
  frame, arguments, index, result, node)` with a thunk `thI(pa_task *t)` that calls the unit's routine
  with `t->env` and the record `t->args` and stores the value at `t->value`; `pa_x_group_join(group)`
  waits until every child has terminated or been dropped and raises the outcome of the least failing
  index *k* in the parent (spec 5.11.2); once every child before *k* has terminated, the queued children
  after *k* are dropped and the running ones are cancelled at their next poll (8.6: the completion that
  fixes the outcome raises `pa_gc_pending` and keeps it raised until the group is done; a cancelled task
  unwinds from `pa_x_stop_world` or, in C programs, from the loop-head poll `pa_x_cancel_poll`), so that a
  long or diverging child after *k* does not delay the outcome. The joining task runs its queued children
  in index order for the same reason (the queues, below). Cancellation reaches whatever lies below a
  cancelled child: its own children and their groups, the futures it created and what those run (a handle
  created there reaches nobody else, so nothing of it is ever consulted). The children after *k* that are
  under way are marked when the outcome is fixed; a task is cancelled when it or a task above it in the
  logical tree carries the mark, which a poll, the end of a join and an await look for; a marked task is
  not started when it is taken from a queue, and a cancelled task asleep at an await is woken to stop
  there. A poll raised for a cancellation takes no lock, and the flag stays raised until the fixed group
  is joined and every worker that was running a task when the outcome was fixed has passed one
  cancellation point: the join waits for the group's children, not for futures created below a cancelled
  child, and a worker running one of those must get its look. Only a worker that is running a task owes
  that look. One that is idle or looking for a task counts itself as running before it looks at the next
  task it starts, and the marks are set by then; the main thread in the user task, which is no child, may
  sit in a read for as long as it likes (the host of an interactive session does) without holding the
  flag up for the others. A task that ends with a group begun acknowledges once more after it has joined
  the units it had spawned: those joins count it as running while they drop a unit, and the user task of
  a session goes back to its host from there. A cancelled task that is looking for work at an await
  stops looking (at a join it waits for its units all the same). A walk up the tree stops where an earlier walk found
  nothing and no outcome has been fixed since. A cancelled task that is running, in place, a future
  created outside the cancelled part (a pending future it awaited) cannot end before that future does,
  and the future cannot end with it, since others may await it: that run of the future is given up
  (X160). A future counts the runs of its body and a task notes the run of its creator it was made in,
  so what the run made is cancelled with it for good; the future unwinds at its next cancellation
  point and is put back, pending and queued again, for whoever awaits it next, which runs the body
  from its start (a body is an isolated computation: nothing it did is seen). The mark is set under
  the pool's lock and only while the future runs, and its end decides under the same lock whether it
  is put back, so an outcome once published is never given up. Before, the task ended only when the
  future did, and a future that never ends held the cancelled task, and the join above it, for good.
  A program meets the case seldom, as the pool takes its tasks: an idle worker takes the oldest task of
  any queue (D60), so a future made before the part that is cancelled is taken before that part could
  find it pending. It is met where the future is made while the part waits for its maker, behind an older
  future that the maker's worker takes when it ends (`tests/gc/given_back.a68`, at five workers); the
  pool's test harness builds it in three shapes (`check_inplace` in `tests/native/pool_test.c`).
  A poll raised for a cancellation alone collects nothing (`pa68_gc_due` says whether a collection is
  due; in the collector's stress mode one is due after an allocation: every poll collected while a
  cancellation was outstanding, and a program of a tenth of a second took minutes).
- `DPAR FOR`: `pa_x_dpar_for(&args)` with `pa_dpar_for_args` (thunk, frame, record, from, by, count, the
  row's element storage, element size, node); the runtime cuts the iterations into chunks, each chunk a
  task. The loop's body is compiled as a chunk routine: its parameters are the control value, the captured
  values, then the first and the last iteration of the chunk, the step and the address of the result's
  elements, and the loop over the iterations is in the routine itself (in the IR: `task-index` writes the
  iteration the chunk is at to the worker's `pa_task_index`, which the logical path and the failure
  selection read; `elem-put` stores the value into its element). The thunk unpacks the task record once
  (`t->control`, the record, `t->index`, `t->last`, `t->by`, `t->results`) and calls the routine, so an
  iteration costs no call (the map over 8 million elements with the body in place, one worker: 0.60 to
  0.38 s, the loop into an existing row 0.22 s). The reference interpreter makes a task of every iteration
  and runs the routine from k to k. With one worker the loop is one chunk (since V7b, where
  the loop has an entry and a device that runs bodies is attached, its first iterations are measured as with more workers, and the rest,
  where the layer does not take it, is a second chunk run in place). With more, nothing is known of what an iteration costs, so it is measured:
  the worker that creates the loop runs its first iterations itself, for 5 microseconds
  (`PA68_MEASURE_NS`) and until the rest of the loop is estimated at four chunks or more, and cuts the rest
  into chunks that take 20 microseconds or more each (`PA68_CHUNK_NS`), at most four a worker. A loop too
  short to gain from other workers has been run to its end by then and queues no task; the clock is looked
  at between batches of as many iterations as took a quarter of the measuring time so far (the routine is
  called a batch at a time meanwhile), so that iterations which suddenly cost more are noticed after few of
  them. Before, a loop was four chunks a worker whatever an
  iteration cost, which made a task of every iteration of a short loop on many workers (20 000 loops of
  256 iterations of 50 ns: 0.27 s with one worker, 2 s with 16, 18 s with 128; now 0.28 s at every
  count). The chunks of a loop that was cut run in parts of about a quarter of `PA68_CHUNK_NS` (the routine
  is called a part at a time, the clock looked at between two), and where a worker is hungry (idle, looking
  for a task, or asleep at a join), the chunk has run as long as a chunk should and the rest of it is worth two
  chunks by what its iterations have cost there, the upper half of the rest becomes a new chunk of the group
  (X159), queued on the queue of the loop's
  creator, whose join takes it as it takes the other chunks (the creator is woken where it sleeps there; on the
  splitter's queue it could lie under the chunks of a nested loop, out of the joiner's sight until the splitter's
  chunk ended).
  So iterations that turn out dearer than the first ones the creator measured no longer leave one worker
  with a long chunk while the others wait at the join: a loop of 4096 iterations whose last 64 hold half its
  work took 0.64 s at 16 workers and takes 0.11 s; loops of even iterations take what they took. The split is
  made under the pool's lock, not where the outcome is fixed or the chunk is to stop, into task tables made
  with room for it at the cut. With one worker the loop is one chunk in one call. The report of
  `PA68_POOL_VERBOSE=1` counts the loops, those cut into chunks and the chunks split.
- `ASYNC`: `pa_new_fut` / `pa_n_new_fut` (`pa_x_async`) creates a pending task whose thunk allocates
  the value cell; with more than one worker the future is also queued, so an idle worker may run it
  before it is awaited. `AWAIT` (`pa_await_run` / `pa_x_await_run`, `pa_x_await`) returns the value of
  a completed future, runs a pending one in the awaiting worker, waits for one running elsewhere, and
  raises a failed one's outcome with the await position appended as a note (5.11.3). A null future (nobody
  gave it a computation) is `F-undefined-value` at once, without a wait (X227). A future that
  awaits itself through this worker's running tasks is the `deadlock` failure. The body is a routine of
  the program or the module the clause stands in, not of the routine that creates the future (X34): all it
  applies from outside are values it holds, its arguments, so its static link is that outer frame and the
  future may outlive its creator (5.8). Its scope is the newest among the scopes of the arguments; the thunk
  checks the result against it before publishing (`pa_check_result`: a result newer than the future is the
  future's `scope` failure, 2.13.8). The value of a `DPAR` and of a `DPAR FOR` is checked against the environ
  of the construct where the construct yields.
- Report `PAR`: `pa_x_par(n, routines, frame, node)` runs the constituents as fibers of the main thread
  (`plan/r1_design.md`): each has its own machine and data stack, switching happens only at a `DOWN` that
  would halt (`pa_x_sema_wait`), at the end of a constituent and at the start of a clause, in creation order;
  `UP` (`pa_x_sema_signal`) makes the halted fibers runnable. No runnable fiber is the `deadlock` failure,
  naming every halted `DOWN`. Jumps are emitted as `pa_x_jump_at(jb, frame, label, node, rnode)` (X242; rnode the
  routine the jump stands in, for the message of D127), which judges
  them first and goes on to `pa_x_jump(jb, frame, label)`: a jump out of a constituent ends the fibers it leaves and
  resumes the fiber owning the target frame before the `longjmp`.  A constituent's jump to a frame that no fiber
  around it owns (a clause of a sibling) is `F-scope` at the jump, and so is a jump of the user task, while the
  postludes behind a jump to `fin` are elaborated, to a frame older than that revocation (`revoke_spares`). Suspended
  fibers are collector roots (`pa_x_fiber_roots`).

The logical task path (`main/DPAR@pos[i]/DPAR FOR@pos[k]/ASYNC@pos`, spec 8.8) names a DPAR child by the
unit's position, a DPAR FOR child by the loop's position and iteration ordinal, and a future by its
creation position under its creator's path; it is the same whichever worker runs the task. A worker
keeps the path of the task it runs as text (`pa_task_path`); `run_task` saves and restores that text
around a task it runs in place, since a future awaited while pending is no descendant and writes its
own path. The iterations of a `DPAR FOR` chunk do not format their index: the chunk records where the
index belongs and which one it is at (`pa_task_index_base`, `pa_task_index`), and `pa_task_path_sync`
completes the text when something reads it (a failure, a new group or future, a nested task). Worker
threads: `PA68_WORKERS=N` (default 1; 0 the machine's cores); a join or await runs queued tasks before
its worker sleeps (the queues, below). Collection (E3) stops the world: the worker whose poll takes the request (`pa_x_stop_world`)
waits until every other worker is parked or has stopped at a poll with its roots published, scans the globals,
the suspended constituents of parallel clauses and the inactive data stack of a session, then what the pool holds
(`pa_x_pool_collect`: every worker's frame chain, data stack and task records, the queues; the futures nothing
reaches, below), sweeps and releases them (`pa_x_resume_world`). Loops whose bodies never allocate poll at their
head so that a request is not held up. Allocation under workers takes small blocks from a per-thread cache
refilled under the allocator's lock; the sweep empties the caches.

The queues. Every worker has a queue of its own, and a task is queued on the worker that creates it. Three
rules say who runs it.

- Its creator, at the join, runs the children of the group that are still queued, the least index first.
  One worker has that order, and failure selection needs it: a child after a failing one may run until it is
  cancelled, and it is cancelled only once the failing one has run (5.11.2). So the children of a group lie in
  the queue with the least index newest (a `DPAR FOR` queues its chunks from the last to the first, a unit of
  a `DPAR` goes under its siblings) and the joiner takes them from that end.
- An idle worker takes the oldest task a worker has queued, child or future: what was queued earlier lies
  nearer the root and is the larger piece as a rule. A future has the same claim as a child because `ASYNC`
  starts a computation (5.8): with the children of every queue first, a future created before a tree of
  pairs was started only at its await and run by its awaiter alone. The price is paid by a program that
  creates futures it never awaits: they take idle workers from children somebody waits for (ten loops
  whose iterations each leave such a future of ten times their work: 2.2 s where the other order takes
  0.9 s at four workers; the fifth review's `sideloop`). The pool cannot know which future will be
  awaited. What the specification offers against that work is the collector's part, not the order's: a
  future that nothing can reach any more may be stopped and reclaimed (8.6 b), and it is (X158, below:
  `sideloop` takes 0.9 s at four workers again). A future that something reaches and that nobody will
  await is not stopped (the review's `specfirst`: three futures held by the program's own variables).
- A worker whose task is blocked at a join or an await runs, besides its own children, only tasks its wait
  needs: tasks below the blocked task (or below the awaited future, if that lies below it) through children of
  groups. Such a task is a descendant, and a descendant cannot hold the handle of a future the worker is
  running (5.9), so running it there cannot make a future wait for a task above it on the same stack. And
  what the wait does not need is never run in place, least of all a future on the chance that somebody wants
  it: it may never end (8.9), and the blocked task would never return where one worker ends. No queue is
  searched for such work: a queue shows its newest task, and since a worker queues what lies below what it
  runs, that one task tells whether the worker is at work below the blocked task.

So no task waits for another worker to come: whoever queued it runs it, or it is a future, which its awaiter
runs. Futures have a queue of their own beside the one for the children of groups, so that the entry of
a future never hides what a worker is at work on; a task carries a stamp of when its worker queued it, and
an idle worker takes the older of a worker's oldest child and oldest future (with the children of every
group before any future, a future created before a tree of pairs was started only at its await, the other
workers idle). The entry of a future that its awaiter has run may stay
behind without hiding anything (it goes at once when it is among the newest of the awaiter's queue, else
when the queue holding it is next swept, which a full queue does before it grows, or at the next collection). The others are there for speed. A queue has a lock of its own, held for one operation; the completion
of a child of a group takes no lock at all unless something is to be told (a failure, a joiner asleep when
the last child ends). The pool's one lock is for sleeping and waking only.

Futures that nothing reaches (X158, Foundation 8.6 b). A future is no root of the collector by being queued or
running: it is kept as far as something that is no part of its own computation reaches it. The collection takes
what the pool holds apart by the computation each part belongs to (`computation_of`: the future it is part of, or
the user task's). A worker's chain is one part, the computation of its lowest task's: everything above that task
was run in place by what lies below it (a future by its awaiter, a child by its joiner, what a blocked worker's
wait needs), so the whole chain is reached when its lowest task's computation is. The main thread's chain is the
user task's, and so is a chain whose lowest task is a child of the user task; these are marked at once with
everything else that is no future's, and nothing of them is sorted (with a part a task, a chain of 20 000 futures
run in place made a collection at one worker a third dearer). The parts left (the chains of workers that run a
future or a child of one, and every queued child of a future) are marked as the records of their computations are
found marked, until no more are, in passes, the collector's stack drained once a pass (drained behind every
computation found, a collection at 128 workers with some 500 futures in their chains took a millisecond more). A
computation left over is reached by nothing but itself: its future is cancelled with what it made (its nested
futures become unreachable in turn) and stops at its next cancellation point, and so is every future of its chains
that nothing else reaches; a future of such a chain that something else reaches has its run given up (X160). A
pending future that nothing reaches is dropped from its queue, and stale entries go too. What the stopped
computations hold stays marked until they have stopped. The record's
links that are no references of the language (`below`, `owner`) are hidden from the collector, which scans a
record as words: a reachable future run in place above its awaiter would otherwise keep the awaiter. A future that
nothing reaches may never end or may fail: a future that is never awaited has no effect a program can see and its
failure is not reported (5.10, 5.11), so what changes is time and storage. A program that drops futures may
allocate so little that no collection is due, while idle workers run what it dropped; so while futures that idle
workers started are running, a watcher (a thread of its own, no worker, made with the workers) asks for a collection
every millisecond at the least (`PA68_REACH_NS`, 0: never) and fifty times as long as the last collection took, which
bounds what the collections it asks for cost to a fiftieth of the time; while none runs it looks every sixteen
intervals. Nothing wakes it: a start of a future takes no lock (one taken there, while 128 workers started up, held
the first future up behind the work its creator had begun). The interval counts a collection's own time, from the
moment every worker has stopped: a wait of 286 ms for a worker that did not poll (the session's compilation, below)
put the next request 14 s away. While a collection waits for the workers to stop, the poll flag stays up, whatever
began the collection: the watcher's request is taken back when the collection begins, and a last cancellation
point owed, passed then, lowered the flag; a worker in a long task never came to the runtime again, and the
collector and every worker stopped for it waited for good (the review: 3 to 9 runs in 48 at 128 workers;
`check_settle` of the pool's test harness builds the case). Only a program that collects asks (natively compiled code,
the session, the pool's test harness: C programs never collect, and there the futures run as before), and not
under `PA68_GC=off`. The fifth review's `sideloop` (ten loops of 64 iterations, each leaving a future of ten times
its work behind): 2.1 s before, 0.9 s at four workers; 1.5 and 0.4 s at sixteen. What a dropped future holds goes with
it: 400 calls that each leave a future holding a row of a megabyte kept 411 MB and keep 20 MB at four workers
(`tests/gc/dropped_storage.a68`).

A task never unwinds over a group it has begun and not joined, because its units write their values into
its frame. When it fails while the units are being initiated (a captured name is dereferenced there, and
`NIL` fails), or is cancelled at a poll between two spawns, the units it has spawned are cancelled and
waited for first (`abandon_open`).

Who sleeps and who wakes. A worker with nothing to run looks through the queues for 50 microseconds
(`PA68_SEARCH_NS`: a sleep and a wake-up cost about that), at a join or an await too, and then sleeps on a
condition of its own: as idle, or as the sleeper of the task it is blocked in. Queued tasks wake one idle
worker unless one is looking already, and the last worker looking that finds a task wakes the next while
tasks are left: tasks that keep coming wake the workers one after another, a burst too short for a wake-up
wakes one. A sleeper at a join is woken by the last child of its group, one at an await by the future's
end, and either by a task queued below its task when no worker is idle. Nothing is broadcast. Each of these
pairs stores first and loads second on both sides (queue the task, then look for someone asleep; announce
the sleep, then look at the queues once more), so one side sees the other and no wake-up is lost.
`PA68_POOL_VERBOSE=1` reports at the program's end how many tasks were run by the worker that queued them,
by idle workers and by workers blocked above them, how often workers slept, how many groups were left
before their join, how many other workers are still at work at the end, how many runs of futures were given back, how many futures nothing reached were dropped and stopped, how many collections the pool asked for, how many chunks of loops were split, how many stacks ended in tasks, and how many steps its questions took over chains of task records (X206: `--per-task walked=N` of `tests/tools/pool-check.py` bounds them by the tasks queued); `tests/tools/pool-check.py` reads it in the worker tests, and `tests/native/pool_test.c`
drives the pool with random trees of groups, loops and futures whose outcomes it computes apart. The
workers are not bound to cores: the scheduler balances between programs, and a bound worker cannot follow
(measured: 16 programs of four workers at once took 6.4 s with the workers bound to the first four cores,
1.5 s bound to the chiplet each program had started in, 0.67 s unbound).

The long copy. A copy of a row whose elements are copied as bytes (`pa_mem_copy`: the copy of a row value,
the assignation to a name whose storage lies without gaps) goes to `pa_x_long_copy` from 64 KiB on, which
from 8 MiB on (`PA68_MEM_LONG`) cuts it into slabs of 2 MiB (`PA68_MEM_SLAB`) and does it in rounds: every
participant, the caller and the workers it called, takes one slab. The number of participants is measured
in while the copy runs. The caller times the rounds: one more worker is tried and kept while the bytes a
second rise by more than a sixteenth; where a step up does not pay, one fewer is tried and dropped if
nothing is lost; the count is kept for the next long copy, which starts from it. Here the runtime does say
where a thread runs. A chiplet is the group of cores that share the third-level cache, as the system
reports it, and a chiplet's path to memory is what a copy exhausts (measured on eight chiplets of eight
cores: 25 GiB a second on one core, 32 on the eight cores of one chiplet, 70 on five cores of five chiplets
and no more on all). So each participant is bound to a chiplet for as long as the copy runs, a new one to
the chiplet with the fewest so far, and is free again afterwards; which core of the chiplet is the
scheduler's choice. With that the count settles at four to five and a gibibyte is copied in 13 ms; with the
same threads placed by the scheduler (`PA68_PLACES=0`) in 27 ms, by the C library on one core in 38 ms. A
copy of three quarters of the shared cache or more (`PA68_MEM_PAST_CACHE`) is stored past the caches.
Nothing but time depends on any of this: the helpers run no compiled code and touch only the two ranges, the
caller never parks (so no collection starts while a copy runs), and the worker tests run with the lengths
forced low and, on rows of 32 MiB, with the lengths as they are and with the number of participants fixed
(`PA68_MEM_WORKERS=n`: every long copy by n workers, nothing measured). `PA68_MEM_VERBOSE=1` reports every
long copy on the error stream. An assignation of rows that
lie without gaps and hold as many elements moves them at once (`pa_assign_flat`, as if through a copy in
between where the ranges overlap) instead of through a copy on the data stack. A row that is taken from a
name only to be assigned by the next instruction is not copied first where its elements are copied as bytes
(`lent` in both emitters): the assignation takes the elements from the name's own storage, so `c := a` of two
row names copies once, not twice (`tests/run/rowassign.a68` holds the cases where the difference could show:
a name assigned to itself, trims that overlap, a flexible name taking a part of itself, rows of rows).
A row that the lowering lends to the bodies of a `DPAR FOR` (X82, `doc/ir.md`) is not copied either: the bodies
subscript the variable's own elements while its creator waits (`tests/run/lend.a68`: what a loop yields is what
the row was when it began, and what the creator assigns afterwards changes nothing that an earlier loop or a
future made in one holds; `tests/effects/lend.a68` pins which rows are lent).

## Shared state

State shared by the program unit and the runtime core (the output column, the POSIX errno and descriptor
tables, `PA_STATE`) is declared `extern` in the ABI text and defined by the unit that defines
`PA_PROGRAM` (the program); the state of one worker thread (`PA_TLS`: `pa_env_counter`, the data stack,
the task path, the collector's frame chain) is thread-local, which a native program addresses as
`%fs:name@tpoff` (local-exec: every unit is linked into the program). `main` calls `pa68rt_init()`,
which elaborates the runtime core's modules, before the program's modules: those of its units that the
routines it exports need (X96, `doc/native.md`, "What a start costs"), which the copy of the standard prelude
it is compiled with is not.

## Known limits of stage 0

Transput, formats and files are PA/68 text of the prelude (`doc/transput.md`); `real` denotations are converted by the C compiler (correctly rounded),
the reference engine converts them itself, so the last digit of a printed real may differ
between E1 and E2 for inexact denotations.
