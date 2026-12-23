# Domains and vector storage

The storage of a `VEC` generator may lie on a device. This is how the collector and the emitters deal with it. What a
device does is in [vec.md](../vec.md).

## The collector's domains

A block belongs to a domain:

| Domain | Storage |
|---|---|
| 0 | the heap |
| 1 | `VEC` storage in the host's memory |
| 2 and up | the shared memory of a library of devices |

Each has its own free lists, account and report. A span knows its domain, so `lookup` tells whether a row lies in `VEC`
storage. A process has at most 30 domains of libraries.

### The host's `VEC` storage

It takes its granules from the heap and gives them back there. It counts toward the heap's allowance.

### A library's storage

The library gives three entries: `map`, `unmap` and `fill`. They must not call the collector.

The collector never reads or writes inside such a block. Clearing goes through `fill`, because the first touch of the
host decides where a page of shared memory lies.

Only blocks without pointers may lie there. So nothing has to be read when they are marked.

### Giving back

A library's arena goes back as a whole, when nothing has lain on it through several collections. The first and the
newest arena are kept. Free runs are never joined across two arenas.

What the library refuses to take back is kept, and used again.

A library says whether its fresh memory is zero. Where it is not, every granule is cleared before its first use.

### Refusals

Where the library refuses an arena, half the size is asked for. If it gives none, the allocation yields null, and the
block is taken in domain 1. The domain goes on when the library gives again.

## When a collection is due

At the first of these:

- the heap has taken its allowance since the last collection;
- a library's domain has taken its own, which depends on what the budgets of its devices leave;
- a library's domain must map more than its first arena;
- the layer of devices asks for one (`pa68_gc_want`).

A collection marks and sweeps every domain. Then each takes its new allowance from what is live.

A new budget lowers the allowance of a domain at once. It raises it at the end of the next collection.

`PA68_GC=verbose` names the cause of every collection.

### The list of what was freed

The layer must learn which blocks were freed. They are listed for it (`pa68_gc_take_freed`), and are put to no other use
until it has taken the list.

The list has a greatest length. A block beyond it is free at once. What the layer has not taken by the next collection
is freed too.

In both cases a mark says that everything may have been freed.

## Vector generators and the table of sites

Every `VEC` generator is a site, with a number in its unit. Every unit with sites has a table, `pa_vecsites_U`, which
the layer reads to place the storage.

Where the optimiser has copied a routine, all copies of a generator are one site.

### What a record says

| Field | Meaning |
|---|---|
| place | where the generator stands |
| element | the bytes of an element that may lie on a device, or 0 |
| bounds | the dimensions, and the bounds that are constants |
| loops | how many loops are around it |
| consumers | the offers, the bodies of loops and the units of a `DPAR` that read the storage |
| host writes, host reads | none, only before the first consumer, after one, or unknown |
| escapes | the ways in which the name is lost from sight |

`rt/c/pa68vec.h` has the layout and its formats. The runtime takes a format that it does not know for no data.

### Where the facts come from

`VECSITES` (`src/ir/vecsites.a68`) finds them in the IR, after the optimiser. Both emitters ask it, and
`pa68ir --vec-sites` prints them.

It follows the name that a generator yields: through slots, lent rows, slices, selections, and into routines whose text
it knows. Anything that it does not know is an escape.

### The order of accesses

An access comes after a consumer where a path leads from the consumer to it, without passing the generator.

An access inside a called routine stands at the call. One reached from another routine through the static chain has no
place, and the field says "unknown".

### What is not counted

The reads of a library routine in the part that runs where the layer refused the offer. They are the same computation,
not a use of the row by the host.

### Bodies of parallel loops

Where a consumer is the body of a `DPAR FOR`, the record says what `DEVSUBSET` decided of it, and points at its profile.

With `--vec` the native emitter writes an entry `pa_vecbody` for each such loop that a device can run, and calls
`pa_x_dpar_for_dev`. The C emitter writes none.

## How a vector generator allocates

As a heap generator does, with its site as well. Without a device every block goes to the heap: `pa_vec_on` is 0, and is
asked first.

## What is linked

The object of the layer comes into a program only with a table of sites. A program without `VEC` has nothing of it.

## How it is checked

| Check | What it holds |
|---|---|
| `tests/native/domain_test.c` | the domains, against libraries whose memory the test protects while the collector runs |
| `tests/tools/vecsites-check.py` | the tables in the native text and the C text |
| `tests/ir/vecsites*.a68` | the facts of `VECSITES` |
| `tests/tools/vecsitescost-check.py` | that the pass stays linear |
| `tests/tools/veclink-check.py` | what is linked |
