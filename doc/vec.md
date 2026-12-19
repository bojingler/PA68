# Vector storage and devices

`VEC` is the third generator of PA/68 (`spec/vec.md`): it yields a name with the scope of a heap name and means what
`HEAP` means. What a device adds changes time only. This document says what release 0.5.0 builds of it: the layer of
devices, the simulated devices it is tested with, OpenCL's and CUDA's devices ("The OpenCL backend", "The CUDA
backend"), the tool `pa68devices`, where a program's `VEC` storage lies and how the scheduler of shared memory places
it. The collector's side (its domains) is in `doc/native.md`, "The collector's domains"; the table of sites the
compiler writes for every vector generator in `doc/native.md`, "Vector generators and the table of sites".

## What a program sees

Nothing but time. A program's values are the same with every device and without one; a device that cannot be loaded,
offers nothing usable, fails its verification or refuses memory is the layer's affair, and the program runs as without
it. `PA68_VEC_VERBOSE=1` makes the runtime say at the end what it attached and why a device was not used.

The layer comes into a program only with its vector generators or, since V7b, with the entry of a `DPAR FOR` body (a
program compiled with `--vec`, any list but `none`, that has a loop whose body a device can run: "The bodies of `DPAR
FOR` loops"). Such a program attaches the devices of its list at its start, as one that writes `VEC` does, also where it
never offers a body: its start takes some 0.2 ms more (1.5 to 1.6 ms against 1.3 to 1.4 ms without `--vec`, with a sim
whose facts are kept: the medians of the table of "The bodies of `DPAR FOR` loops"), and it forks `pa68devices` once
where the facts are not kept. A program that has neither attaches nothing whatever `PA68_VEC` says, and starts no thread
for devices. The reference interpreter attaches nothing (`VEC` is `HEAP` there); the compiled engines and the compiled
session do.

## Attaching

A list of devices is `none`, or items separated by commas: `sim:FILE` (the simulated devices of a record file),
`opencl` (OpenCL's devices), `cuda` (CUDA's devices), each with selectors behind colons, and the words `any` and `verify` (recognised; they do nothing in
this release). A selector is an ordinal (digits: the device's place in its library, for the sim in its file), `gpu`,
`cpu` or `accelerator` (its kind), eight hex digits or more (a prefix of its UUID, dashes not counted), `copies` (its
own memory only, no shared memory), `hmm` (recognised; this release reaches no host pages from a device), or anything
else (its name, letters in either case). Every selector of an item must hold. A sim's file ends at the first colon
behind `sim:`. A device reached twice (its UUID) counts once; where OpenCL and CUDA reach one device, the view that
works is kept, CUDA's where both do. A list holds at most eight items and 4095 bytes (of
UTF-8: lengths are counted in bytes everywhere); a longer one is refused, by a tool with status 2 and at run time by a
line of the report, never cut.

The list comes from `PA68_VEC`; without it, from the executable's default, which `pa68c --vec=LIST` records in the
program's text (`pa68nc`, `pa68cc` and the run wrappers hand the switch on); the session takes `--vec=LIST` on its
own command line (`pa68i`); `pa68run` takes the switch and ignores it. `PA68_VEC=none` attaches nothing whatever was
recorded. A value of `--vec` that is no list ends the tool with status 2; a list in `PA68_VEC` that is none is said in
the report, and nothing is attached.

When a program starts, the layer starts a thread of its own (256 KiB of stack) that attaches the devices while the
program runs; until a vector generator of the program finds them attached, `VEC` storage is the heap's.
`PA68_VEC_TUNE=attach=wait` attaches before the program runs (the tests that assert a path use it). The thread
touches neither the collector nor the pool: the first vector generator that finds the devices attached *adopts*
them (their budgets, and a domain of the collector for each device's shared memory).

## The facts of a device

A device's record is the list of its facts (`rt/c/pa68vecrec.c`: identity, code, the floating-point formats, memory,
rates, shared memory, limits, state), each with its state: *asked* (announced by the library), *verified*, *measured*,
*given* (by the user), or *absent*. The layer leans on a capability (the kinds of memory, fresh shared memory being
zero) only where it is verified or given: a device that announces what it does not do is found out, and a device
that has not been verified gets no shared memory. A fact of time (sizes, rates) is taken in any state.

The facts of a device are kept in a file, `$XDG_CACHE_HOME/pa68/devices/UUID-LIBRARY.record` for a device a library of
a driver reaches (each library keeps its own view: X176b), `UUID.record` for the sim's (`$HOME/.cache/...` without the
variable), and taken only where it is a regular file (X176c) and the driver's, the backend's and PA/68's versions in it
are those of the device and the runtime. Where there is no such file, the layer starts `pa68devices --measure ITEM --uuid UUID` as a child (found
through `PA68_DEVICES`, which the run wrappers set to the tool beside them, else on the `PATH`), reads the record from
its output and waits at most `probe_limit` seconds (20; `PA68_VEC_TUNE=probe_limit=S`). A child that has not ended
then is killed, and the device is set aside for the run; so is a device whose verification fails, and one whose
verification wrote its record and has not ended by then. The child never outlives the program, however the program
ends (by `stop`, a failure, status 71, a quick end before the verification began): it ends with the thread that
started it, and by itself at its time limit. When the program ends, a verification still running is ended, and the
report waits for the devices at most `probe_limit` seconds (it says so where they were not attached by then). The child writes
the file through a temporary name, so that two programs never read half a record; `PA68_VEC_CACHE=off` keeps no file.
Without the tool, a device is attached with what it announced, and nothing that needs a verification is used.

## Budgets

How much of a device's memory a program's `VEC` storage may hold is its budget: `PA68_VEC_MEMORY=AMOUNT`, else the
executable's `--vec-memory=AMOUNT` (or the session's), else `default`. An amount is a size (`64M`, `1.5G`: digits, a
point with digits, and K, M, G or T), a share of the memory free when the device was attached (`75%`), `default` (that
free memory less a tenth of it or 1 GiB, whichever is larger: nothing on a device of less than 1.1 GiB), or a list of
such, items with selectors of the list in front (`8M,sim:1=4M,sim:accelerator=2M`: an item without selectors is for
every device no other item selects), at most eight items and 255 bytes. A share is judged on its digits: `100.0%` is
the whole free memory, `100.0000000000000001%` is refused. A budget above the device's memory is the device's memory. A budget of 0 gives
the device no shared memory. The budget is the allowance of the device's domain of the collector: when the program
has taken that much of the device's memory since the last collection, a collection comes.

## Where `VEC` storage lies

A vector generator's block lies in the shared memory of the first device that has a domain of the collector, where
the block holds no pointer (plain values, which a collection never reads), the program collects (it is compiled
natively), and the block is at least `min_shared` bytes (the device's fact, `PA68_VEC_TUNE=min_shared=N`); a block the
shared memory refuses, and every other block of a vector generator, lies in the heap's arenas as `VEC` storage on the
host (domain 1). A vector generator whose elements the compiler finds no part to place (a structure with a file, a
channel or a format among its fields: its site's element bytes are 0) is never placed, although the collector takes
a file and a channel for plain values. A device gets a domain of the collector where its shared memory is verified, it is not unified (a
device that works on the host's memory needs none), the list does not ask for copies, and its budget is not 0. A
program compiled through C collects nothing and gets no shared domain. The table of sites is not used to place
storage by itself: the scheduler of shared memory decides (below), each block is counted by its site and domain, and
the report says the counts.

## The scheduler of shared memory

`rt/c/pa68vec_sched.c` (X177c; `plan/x177_design.md` 4) decides where `VEC` storage lies and what moves when, for one
device: what lies where in shared memory is a matter of time only (it is coherent, and a move changes no value), so it
decides by cost, from the device's facts read once at the adoption, the table of sites (format 2 or 3, `doc/native.md`) and
what it has seen in the run, and keeps a belief of where every granule lies, asked of the backend where it can tell
(the entry `where`).  It has no thread and one lock, never held across a wait, a collection or compiled code, nor
while the collector is asked anything that takes the collector's lock (which is taken before the scheduler's where the
collector maps an arena): a thread that asks while it holds it ends the program at once, so the order is checked in
every run that plans, not left to a deadlock that comes once in many runs.  Under `PA68_VEC_TUNE=plan=driver` the layer
calls none of it.

Its tables (as rebuilt after the reviews of X177b+c): the units (a block of a vector generator in the shared domain, a
result, a block on the host whose site learns) in a treap by their bases, so that finding the unit that holds an address,
making one and dropping one cost the logarithm of their number; for every granule of an arena the belief (home, on the
device, a read copy), the pins of the computations in flight, the live units on it, the number of the last move queued
on it, whether read-mostly advice is in force on it and how many live units ask for it there; for every device the
granules believed on it, the granules pinned (each once), the moves queued and those known to have run (settled: a
computation's end settles every move queued before its plan ended, the device having one ordered stream), eight lists
of eviction candidates (a site whose consumers come round in a loop or not, a value or a name, never used or used),
each in the order of the units' last uses with a treap beside it that finds where a unit goes, and the granules on the
device that no live unit lies on (dead).  A unit lives until the collector frees its block, a map's result too (the
program holds the row: a loss must count it, and its next use is planned like any other), but for a sum's value, which
the layer reads behind its computation and the program never holds.  Every unit with a granule believed on the device
is in a list or in a computation's working set: a move to the device lists the units on the granules it takes (a
neighbour taken along is a candidate from then on, and its refresh learns when the host takes it home), a move home
takes out of the lists the units it leaves with nothing there, a unit at home is in no list.  All of it grows by
doubling in C memory, under the lock, and nothing of it is the collector's.  A plan and its after-phase touch the units
the computation names, the candidates they take, the units on the granules they move and the granules of all of them,
nothing else; the report (`PA68_VEC_VERBOSE=1`) counts that work, the walk of the dead granules included, and
`tests/tools/schedscale-check.py` holds it to the logarithm of what the scheduler holds.

- **Placement**, at every allocation of a vector generator: fewer bytes than `min_shared`: the host (domain 1); a site
  whose table says that only host code uses it (no consumer, no escape): the host; one that the library offers: the
  device's shared memory, unless even a computation on the whole block there would not pay (`offload=model` with the
  host's rates); a site whose table says nothing (format 1, an escape without an offer, `PA68_VEC_SITES=off`): its
  history in the run (a block of it offered: shared; a block freed unoffered and none offered: the host; a block of it
  on the host that is offered later sends the next ones back; not under `offload=never`, where nothing is offered);
  else D89's default, shared.
- **The plan**, before every computation the layer gives the device: the units of its working set W (the granules of the
  operands and the result) are asked where they lie (`where`, in chunks of 256 granules, every granule of a unit of any
  size; a granule whose last queued move has not settled keeps its belief, so that an answer from before another
  thread's move ran does not undo it); W beyond the budget beside the granules other computations pin: the host does it
  (its operands brought home by prefetches first; a W beyond the budget itself is cut into pieces before any plan where
  two pieces fit: below, "Pieces and the kept part"); W's bytes not on the device beyond the room:
  dead granules go home first, in runs (a prefetch a run), then a collection where the domain has taken, since the last
  one, at least as much as the plan still lacks (a collection gives back at most that), then the candidates go home by
  a prefetch in the order of their lists, each asked where it lies when it comes up and sent home only while the plan
  still lacks room behind that answer (what already went home makes room without a move); a candidate is a unit with a
  granule believed on the device that no computation in flight pins and W does not need, and those granules alone go
  home (since X177d: a unit pinned or W's in part, as a row of a computation cut into pieces is for as long as the
  computation runs, is a candidate for the rest, and its kept part can make room for another plan or for its own pieces); a granule a computation in flight pins never goes home, and a unit with read copies among the
  granules it sends ends its advice first (the copies dropped, no move).  Then what of W is not on the device moves
  there by a prefetch: a read copy only for a unit advised so, on a granule where the advice is in force and that no
  range of W writes, so that the belief never holds a copy where the device holds the granule alone (a loss would
  take it); W's granules are pinned.  A plan that still finds no room has met something no rule covers: under
  `PA68_VEC_VERBOSE=2` it asks `where` of the device's every granule (it changes nothing) so that sched-check can hold
  the belief against the truth.
- **Behind it**: the computation's pins go; the moves queued before its plan ended have run; the granules it wrote lie
  on the device alone (a read copy the device writes is no copy any more); a result below `return` (1 MiB) comes home by
  a prefetch (the layer reads it at once); a name whose site the host writes or reads after a device use (the table),
  or that the host has taken home after one (the history), comes home by the return rule: the granules the host took in
  the last pass (the faults the refreshes saw since the last return; a pass in which it took none keeps those returned
  the last time, which the host found at home), those alone where they are at most half of the unit, the whole unit
  where they are more, nothing where nothing is known yet: the host's faults teach it.  One guess is made: a unit of at
  most 16 granules goes home whole at its first return where nothing is known.  (A unit sent home whole at every return
  never learned the host's part, the host finding it home and never faulting; the granules the host ever took sent
  home at every return grew to the whole row: the second review's N4 and N5.)  Since X177d what goes home is what the
  host took in two passes in a row, both seen as faults: a host that takes other granules each pass (a different one, a
  different quarter or half of the row) would find what went home untouched, and the next plan would bring it back for
  nothing (X176e's review on a real device: 1948 moves home and 1963 back in 60 passes; on the sim's clock a row whose
  quarter the host writes, another each pass, cost 1.17 times the driver alone, its half 1.04; now 0.78 and 0.80, nothing
  going home).  A granule sent home stays in the set while the host takes it, which it does invisibly (it finds the
  granule at home), so the rule probes (the third look's C1): at the second return since the last probe, then twice as
  many after each probe the host answered, up to eight, nothing goes home (`return-probe`) and the unit stays on the
  device; at the next return, of the granules sent home before, those the host took meanwhile (faults) stay and the
  others are forgotten.  A row of 17 granules mapped 300 times, the host writing it behind the first three maps only:
  19.4 ms on the sim's clock where a host that never writes gives 19.3 and the rule of X177c 27.9; a host that takes the
  same granule every pass meets a probe every eighth return (a row of 16 granules at 300 passes: 38 probes, 13.59 ms
  against X177c's 13.40), and a host that writes a different granule each pass gets none (a row of 128 granules, 300
  passes: 17.32 ms against 20.78).  The interval's cap (the review of X177d, C1: without one, a host that wrote for K
  passes was learned to have stopped only about K returns later, and every such return of a row mostly written moved it
  home and back) was chosen by a table of 300 sums on the sim's clock, ms, with the returns home made after the host
  stopped in parentheses: a row of G granules, W of them written behind each of the first K sums or behind every sum
  (`plan/scratch/x177/table/cap_table.py`):

  | G, W, K       | cap 4      | cap 8      | cap 16     | no cap       | never written | the driver alone |
  |---------------|------------|------------|------------|--------------|---------------|------------------|
  | 64, 40, 30    | 24.83 (0)  | 24.14 (0)  | 23.91 (0)  | 23.91 (0)    | 9.44          | 50.42            |
  | 64, 40, 100   | 59.91 (2)  | 57.13 (2)  | 59.42 (10) | 65.59 (26)   | 9.44          | 123.82           |
  | 64, 40, 150   | 83.29 (0)  | 79.13 (0)  | 80.72 (8)  | 120.79 (104) | 9.44          | 176.25           |
  | 17, 1, 150    | 11.05 (0)  | 10.96 (0)  | 11.06 (8)  | 12.62 (104)  | 8.36          | 21.35            |
  | 64, 40, every | 155.91     | 147.29     | 143.13     | 140.13       | 9.44          | 333.01           |
  | 17, 1, every  | 13.69      | 13.51      | 13.43      | 13.36        | 8.36          | 25.27            |

  With the 4090's measured facts (X176's records r2 and review_b) the order is the same: a cap of 8 is the least, or within
  one per cent of it, where the host stopped (r2 at K = 100 and 150: 82.58 and 114.89 ms against 98.30 and 183.87 without
  a cap; review_b: 89.76 and 124.75 against 102.64 and 189.64), and costs up to six per cent against no cap where the host
  writes every pass (review_b: 233.17 against 220.16).  So, measured: a host that stopped is learned within eight returns
  whatever it wrote before (in these shapes at most two returns home behind the stop, where without a cap there were up
  to 104), and the time behind the stop is then that of a row never written; a host that keeps writing meets a probe
  every eighth return (38 in 300 passes, 7 without a cap).
  And a return is made only where it pays by the device's facts: its prefetches home (`shared.move_lat` each, the bytes
  at `shared.move_out_bw`) against the host's faults it spares (a granule each at `shared.fault_out_bw`, which is how the
  sim charges a host's fault and how a device's measure takes it: the host reading what lies on the device); the move
  back to the device comes either way.  A device whose host faults cost next to nothing gets no returns
  (`return-dear`).  A host write to another block in a
  granule the unit shares is no touch of the unit.  A value read by both sides is advised read-mostly; its advice ends
  when its unit is freed or its copies are dropped, and is withdrawn from a granule when no live unit with the advice
  lies on it, not while a computation in flight pins it (then at its last unpin).  Where the model gives the work to
  the host, its operands come home by prefetches first, not by the host's faults.
- **A lost device** (D89): the backend's answer where it has one (the sim: exact), else, or where it answers that it
  cannot tell (-1; the sim with `sim.lost_exact = no`), the scheduler's belief, each unit asked where it lies once more
  where the backend can tell (everything queued before the loss has run): a live unit with a granule only on the device
  ends the program (status 71).  The driver alone (`plan=driver`) has no belief and counts everything there as lost.  A
  move home that meets the lost device, and a wait behind moves home that reports the loss, are met by the same rule.
  Such a move ends the work it belongs to: the plan (the host does the computation), the rules behind a computation
  (the units after it get nothing: a result below `return` is not returned), the host's work and a division's host
  part (the units after it stay where they lie); no move to or from the device can succeed any more, and the layer
  meets the loss behind it (X226).  A vector generator's block made while another thread meets the loss goes where the
  layer chose before it (X226: the layer read its placing device again, after the loss had set it aside, and took the
  domain of no device for it; `PA68_VEC_TUNE=place_wait=MICROSECONDS`, a test aid, widens that window, and
  `tests/vec/plans/place_loss.a68` meets it in vec-check's sweep of losses).  A loss at a launch meets the operands the plan
  has moved there, which the computation holds; a loss met by a move finds there only what earlier computations left
  (the return rule may have sent it home: `tests/vec/offer/lost.a68` under `lost_move.rec`).
- **Pieces and the kept part** (X177d): a computation whose working set, counted in granules as the plan counts it, is
  beyond the budget is cut by the layer where two pieces fit beside each other: a map into ranges of elements, a sum
  into nodes of PARALLEL's tree (halves, the library's rule; a node holds at most a piece, so no leaf of the kernel is
  ever cut: the device sums a node as the whole would, and the layer adds the nodes in the tree's order with the
  library's checks at every node, so the bits are the whole's and an overflow or a value that is not finite is met
  where the library meets it).  Two pieces are in flight: piece j + 1 is planned and launched before piece j is waited
  for.  Each piece is planned as a computation; behind it, the leading granules of W (range by range, a granule two
  pieces share counted once) up to `budget - 2 * piece` stay on the device (the kept part: a working set that comes round
  again finds them there), the piece across that bound keeps the granules it adds below it and the granule it shares
  with the piece before (by granules: the kept part reaches its bound whatever the sizes of the nodes or ranges, the
  review of X177d's C3), and the rest go home behind their launch (streamed); the rules behind a computation (results,
  the return rule, advice) run once, behind the whole, at its finish, which every computation cut into pieces has: with
  the rules where the device did it all, its line alone where it stopped (the review of X177d, S1).
  The piece is `PA68_VEC_TUNE=piece=BYTES`, else an eighth of the budget in granules, raised to
  the least a computation needs (two granules a range for a map, a leaf of the kernel and its slot for a sum).  Where
  no two pieces fit (a piece too large for two beside each other, or a budget below two of the least), nothing is cut:
  the plan of the whole finds no room, its operands come home first by prefetches, and the host does the work.  On a device with memory of its own each
  piece has buffers of its own, its operands copied in before its launch and its result copied home by the launch; a
  piece refused at its buffers, a copy or its launch gives back what it holds, and what it queued once the device has run
  it, as the whole's path does (the review of X177d, G2: the sim's report says what of its own memory is in use).  A
  piece that does not end within `launch_limit` sets its device aside where it is waited for: the other piece in flight
  is queued behind it and never begins, and its wait, like any other offer's on that device, gives up there (G1); the
  host does the whole.
  The default comes from a table of three passes on the sim's clock, a device of 16 MiB whose budget is its memory,
  against the driver alone, which meets what the device holds (W in budgets: a map's operand and result, a sum's
  operand):

  | W    | maps: B/4 | B/8  | B/16 | B/32 | B/8, kept part planted out | sums: B/4 | B/8  | B/16 | B/32 | B/8, planted out |
  |------|-----------|------|------|------|----------------------------|-----------|------|------|------|------------------|
  | fits | 0.26      | 0.26 | 0.26 | 0.26 | 0.26                       | 0.27      | 0.27 | 0.27 | 0.27 | 0.27             |
  | 1.01 | 0.50      | 0.40 | 0.37 | 0.41 | 0.78                       | 0.17      | 0.12 | 0.12 | 0.15 | 0.30             |
  | 1.25 | 0.36      | 0.31 | 0.31 | 0.36 | 0.52                       | 0.18      | 0.14 | 0.14 | 0.17 | 0.28             |
  | 2    | 0.27      | 0.25 | 0.27 | 0.32 | 0.34                       | 0.20      | 0.19 | 0.20 | 0.24 | 0.27             |
  | 2.5  | 0.26      | 0.25 | 0.27 | 0.32 | 0.31                       |           |      |      |      |                  |
  | 4    | 0.25      | 0.25 | 0.27 | 0.33 | 0.28                       | 0.22      | 0.22 | 0.23 | 0.27 | 0.25             |
  | 8    | 0.24      | 0.25 | 0.27 | 0.33 | 0.26                       |           |      |      |      |                  |

  (the scheduler's time as a share of the driver's alone; `plan/scratch/x177/table/piece_table.py`).  An eighth is best
  or within six per cent of the best on every row (a sixteenth is better by six per cent at 1.01 budgets of maps, by
  three at 1.01 of sums and by one at 1.25 of either; a quarter by three per cent at eight budgets of maps): a larger
  piece keeps less (the kept part is the budget less two pieces) and a smaller one pays a plan and a launch more often.
  The kept part is what makes the second and the third pass cheap: at 1.25 budgets three passes cost 0.31 (maps) and
  0.14 (sums) of the driver alone, 0.52 and 0.28 with the kept part planted out (`tests/tools/schedcost-check.py` bounds
  them at 0.4 and 0.2).  The design had estimated three times faster than the driver from a real device's rates; on the
  sim's rates it is 3.2 times (maps) and 6.9 times (sums) at 1.25 budgets.  There is no cliff at the edge: from a W that
  just fits (three granules short) to one of 1.01 budgets the scheduler's three passes go from 1.75 to 2.89 ms (maps)
  and from 0.97 to 2.36 ms (sums), the driver alone's from 6.84 to 7.30 and from 3.55 to 18.96 ms; what moves at every
  pass is the two pieces in flight and the hundredth beyond them.  A sum's nodes are smaller than a piece (a row of 1.25
  budgets at B/8: sixteen nodes of 20 granules); nine lie wholly in the kept granules and stay, the tenth crosses the
  bound and keeps its ten granules below it, the rest stream.  At the sizes the contract does not name, the same table
  against the kept part bounded at a node's or a range's boundary as before the review of X177d's C3
  (`plan/scratch/x177/table/c3_table.py`):

  | W            | maps 1.0 | 1.01 | 1.02 | 1.03 | 1.05 | sums 3 | 4    | 5    | 6    | 8    |
  |--------------|----------|------|------|------|------|--------|------|------|------|------|
  | by granules  | 0.40     | 0.40 | 0.39 | 0.39 | 0.37 | 0.20   | 0.22 | 0.22 | 0.22 | 0.23 |
  | at a boundary| 0.43     | 0.42 | 0.41 | 0.41 | 0.39 | 0.21   | 0.22 | 0.22 | 0.22 | 0.23 |

  (the bound by granules is the cheaper on every row, by 0.3 to 5.6 per cent).  The kept part holds a map's result's
  leading granules too, which the host's reads of the result then fault home: a map whose result the host reads whole
  (`a * 2.0`, three passes) costs 6.44, 7.78 and 11.97 ms at 1.01, 1.25 and 2 budgets against 5.65, 6.99 and 11.19 with
  the kept part planted out, within the driver alone's 12.37, 19.90 and 43.15 (the review of X177d, C2, accepted as a
  cost of the design; sums, maps whose result the host does not read whole and rows summed in turn gain from it).
- **A freed block** gives back every granule wholly inside the storage it owns (`pa68_gc_block_storage`: a large block's
  whole run, the header before its elements and the slack behind them included), to the scheduler's belief and to the
  backend's discard alike: by its elements alone the first and the last granule of every freed row stayed on the device
  held by nothing, and a collection gave back less room than the rows it freed had taken.

Corrections of the concept (`plan/vec/concept.md` 4.8; `plan/x177_design.md`, section 9) that this builds: the "heap" of
placement is domain 1 (VEC storage on the host, which a device with memory of its own can still be offered); a site goes
to the host when a block of it was freed unoffered and none was offered, and comes back when a block of it on the host
is offered (the concept's "none offered yet" would misplace every program that makes its rows before it computes); a
lost device is judged by the backend's exact answer where it has one; one ordered stream a device (overlap is the
backend's freedom); results lie in the device's shared memory and those below `return` come home behind the work; and a
full device asks for a collection only where the domain has taken, since the last one, at least as much as the plan
lacks, where the concept asked for one whenever it had taken anything (a result of eight bytes since the last made every
plan on a full device collect; blocks that were live at the last collection and have died since are not counted, a
collection that misses them costs less than one at every plan).  The layer's trigger 2 (below) keeps the same rule: a
collection gives back at most what was taken since the last one.

`PA68_VEC_VERBOSE=2` writes every event and decision of the scheduler with its inputs, a line each, to the standard error
or to `PA68_VEC_LOG`, and the sim writes its own lines there (`pa68 sim:`: its answers to `where`, the advice it took,
what a loss took).  Every line is written whole, by one write under one lock, and every end of the run that the layer or
the runtime makes on purpose ends the log: the exit (as the last act of the layer's own end), the end by a lost device's
values (also from the fault handler, where it takes no lock that could be held), the collector's aborts at a fault of its
own and the scheduler's abort at a broken lock order.  The end waits a second at most for the line in progress, writes the
log's last line, `log-end why=exit|lost|abort offers=N` (N the offers in flight then), and nothing is written behind it: a
later line is lost, never cut (before X196 about one run in 2100 under load ended its log in the middle of a line where a
lost device ended it).  Where the line in progress does not end within the second (a pipe nobody reads, a full device) the
end goes on without its line, so that no end waits for ever on the log.  What does not end the log and may cut its last
line: a panic of the system layer (an unwrap or an index of Rust's that fails: it is built to abort), a signal's default
action (a fault that is not the layer's, a kill).  Whole lines are promised for `PA68_VEC_LOG=FILE`; on the standard error
the log's lines are whole against each other, but the collector's verbose lines are written there in pieces and may come
between them.  `tests/native/vec_log_test.c` holds a line of each writer half written while each end comes.
`tests/tools/sched-check.py` makes every decision again by the rules above from the inputs of the log,
takes every refresh from the sim's answers alone (a backend without `where`, CUDA's, is asked nothing: the belief
stands), refuses a read copy believed where the sim's advice is withdrawn and a
withdrawal the scheduler reports that the sim's own line does not show, judges which piece of a computation cut into
pieces stays by the kept part's rule and that no piece is larger than the piece, asks at the end of the log that every
computation cut into pieces had its finish, whose rules run over the whole its pieces cover (the line of one that ended
well names that whole, one that stopped has a reason in the log), and that its pieces had one
size, the tune's or the default (the review of X177d, S1, S1b), ends the work a move that meets the lost device belongs
to as the scheduler does (X226: it had gone on expecting the rules of the units behind, two runs in a thousand of eight
futures meeting a loss at 128 workers), holds the working set that the plan line and the line behind a computation
(`after ... w=...`) name to the plan's first line (a working set that changes under the scheduler is its caller's
defect, which it names as such: before X198 a stop on a worker ran the program's end on the main thread's stack and
wrote over an offer's working set there, and the judge said `settled k=K: the rules unpin unit U first`), takes the
working set of every line whole (the log names every range of the largest there is, a body's 65; one beyond would end
in `+`, which it refuses: until X226 the log named eleven, and a body that reads twelve rows or more was a
disagreement), takes a working set of no range as one (the host's work for a body that reads no row and lies beyond the
budget, `host k=K w=`: it could not read the line, the review of X226), says of an after line that names no working
set that it is a log of a runtime before X226, sends a unit's ranges home one after the other as the scheduler does
(a lost move leaves the advice of the ranges behind it as it was; `tests/native/sched_lostmove_test.c` makes each case
without a program), reads a loss's lines as one
block (the scheduler writes
them so, a backend's own answer as `lost-answer`, and nothing for a device it does not plan: O2, O1) and a log cut by the
end of a program at a loss that ended it, asks for the end's line as the last line of every log, and accepts computations
left unfinished behind it where offers were in flight at the end (futures nobody awaits) or the end was no exit (X196),
judges the belief at a loss by what the loss took and, at a plan that found no room, against the sim's answers for the
whole device (a granule believed there that lies at home fills the budget with nothing); it fails where the log decides
otherwise in either direction.  One input is taken on trust: the collector's answer whether a block is live.  `tests/tools/vec-check.py` sweeps losses at every move and launch of the review's
programs (`tests/vec/plans`) with the sim exact and with the belief, with and without `where`, and asks the same outcome.  `PA68_VEC_TUNE=plan=driver` launches a computation
whole with no plan (the driver alone: the baseline the cost checks compare with); `PA68_VEC_SITES=off` makes the table
say nothing, `scramble` reads it through a fixed garbling (a test aid: the table is a hint, and every output stays the
host's).

At the end of every collection the layer takes the blocks it freed in a device's shared memory and tells the device
that their contents are not needed (a device then need not move them home; the sim writes a pattern over them, so
that a block told so while it is still in use would show in a program's values).

## The offer of whole-row work

The library's whole-row operations offer a device the whole computation before they do it: every operation of `ROWS`
(the elementwise arithmetic on `[] REAL` and `[] INT`, scalar broadcasting, monadic `-` and `ABS`, `WIDEN`, `ENTIER`,
`ROUND`) and the sums `sum_real` and `sum_int` of `PARALLEL`. Each asks first whether a device is ready
(`pa68_vec_ready (ELEMS a)`, a hole that is a load of the layer's word and a test of the row's length natively and an
expression through C, so that a program with nothing attached pays a load and a branch an operation; it takes the
length so that it is a call, which stands in place, where a parameterless routine would be called), then offers it (the holes `vec offer real`, `int`,
`widen`, `entier` of the standard prelude, the library's as the runtime's kernels are), and does it itself where the
offer yields a row without elements. The reference interpreter never offers.

The offer, and the kernel that follows an offer declined, stand in routines of their own (`offered_real_rows` and its
kind in `ROWS`, `offered_sum_real` in `PARALLEL`): the native prologue writes the zero pattern of every row a routine
declares by a call at every entry, reached or not, and a row of the offer declared in the operation itself cost a
fifth of an operation on a row of one element. With nothing attached, natively, an operation of `ROWS` on rows of one
element takes 37.7 ns where it took 35.3 before X172d, `sum_real` of one element 13.0 ns where 11.7; with `--opt` the
optimiser puts the offer's routine in place in `ROWS`'s operators and its rows with it (39 ns where 32.8, a matter of
the emitter: `ROADMAP.md`), and `sum_real` takes 7.4 ns where 6.7. `tests/tools/readycost-check.py` bounds the four.

The layer (`rt/c/pa68vec.c`, `pa_x_vec_offer`) gives a computation to a device only where

- an operand lies in `VEC` storage (a row variable reaches an operator or a routine of the library as it lies, without a
  copy: X83 lends it to a routine that reads it in place, and since X172d to an operator declared with such a pure text);
- no C function that may wait runs beside the program (it may hold any of the program's storage);
- a device does it exactly, by what its verification found (`binary64 = native`, `binary32.denormals = yes`, and
  `binary32.div = correct` for a quotient; an integral operation always; what is only announced is not leaned on; no
  operation of this release has a product followed by a sum, so contraction is not asked);
- the device reaches the operands (in its shared memory, on the host's memory where it is unified, or by copies into
  memory of its own where that is verified; through C only the last two) and the working set fits its budget;
- and `PA68_VEC_TUNE=offload` says so: `never`; `always` (the device the model finds fastest); or `model`, the default:
  the device's time, its latency, the moves of what does not lie on it yet (or the copies), the work at its bandwidth
  or its rate, and the return of the result, times `margin` (1.5) must be less than the host's time for the work at
  the host's bandwidth and rate. The host's rates are a record's `[host]` section where one gives them (one thread's
  bandwidth and rates, as written for the tests); else, where a device of a real library is attached and `model`
  decides, the facts' file `host.record`. It is taken where it is a regular file of one `[host]` section that names this
  processor and this version of PA/68 in their states, has every rate the model reads measured, in range and once, and
  nothing else;
  else, where the memory limit of the program's control group leaves room, `pa68devices --measure host` makes it in a
  child that the program's end does not end (a program shorter than the measurement leaves the file for the next one).
  The host's time for n elements is n over the rate measured at the pool's count of workers (as the pool reads
  `PA68_WORKERS`; between two counts measured, on the line between their rates), scaled by the bytes an element where the
  computation moves other than the measured kernel. Without the host's rates `model` offers nothing, and the report counts
  such offers as "a rate not known". A rate of the device that the model needs and its record lacks is counted so too.
  The report names where the host's rates came from.

One side does the whole computation, or, since X177f, a device and the host divide it (the next section). The thread
that offers waits for the device as a computation: it leaves the active workers for the wait (`pa_x_wait_begin`), so
that another worker's collection goes on, and the layer holds the operands and the result in a root of its own. Under
`PA68_GC=stress` the layer collects at every moment of an offer where it holds something (before it decides, between
the result's allocation and the launch, behind the wait, behind the outcome), so that a reference held in no root is
lost in the tests, natively. What goes wrong goes back to the host:

| What happens | The layer | The program sees |
|---|---|---|
| an element the device would not give (an integer leaving the integers under the check, a real not finite under the check, a NaN) | not done | the library's text does the whole computation and fails, or not, where it does |
| memory refused (a buffer, the shared domain) | not done; the device stays | nothing |
| a launch or a copy that fails | not done; the device set aside | nothing |
| a launch that does not end within `launch_limit` (10 s) of its beginning | not done; the device set aside | nothing |
| the device set aside while the offer's launch waited behind another's | not done | nothing |
| the device lost (D89) | set aside; a collection; what only the device held of a block still in use is gone | `F-resource-exhaustion`, "the device that held these values was lost", status 71; otherwise nothing |

A launch's limit counts its own work, from when the device begins it, not the work queued before it in the device's
stream. Where an offer stops waiting (its launch did not end, its device was set aside, a copy failed behind one that
was queued), the device may still run what was queued: the launch's record, the device's buffers and the program's
blocks it reads and writes (the operands, the result, in a root of the layer's) are kept until the device has ended
them, or until it is detached at the program's end; the report says how many were kept and given back.

A host access to storage a lost device held, before the layer has met the loss, ends the program in the same way
(the runtime's fault handler asks the layer). Where every device is set aside, `VEC` is `HEAP` again. At an offer a
device's shared memory that holds more than its budget asks for a collection where it has taken, since the last
collection, at least as much as it holds beyond the budget (the collector's trigger 2; since X177c, as the scheduler's
plan: a collection gives back at most what was taken since the last one, and a row beyond the budget that the program
holds made every offer collect for nothing; otherwise the offer goes on, and its plan evicts or gives the work to the
host). Storage that lies on a device comes home before a C function is called (see
the simulated device): native code asks the word `pa_vec_away` before the call.

## Co-execution: one computation divided between a device and the host (X177f)

Where the model chose a device for a computation it may do whole (no pieces), and that device either is the scheduler's
(its shared memory holds the operands and the result: a native program) or works on the host's memory
(`memory.unified`: natively and through C), the layer weighs dividing it: the device takes the head of a map (the
elements `[0, k)`), or the nodes of PARALLEL's tree left of a node boundary `k` of a sum, and the host the rest, on the
offering thread and the pool's workers that are idle or looking for a task at that moment (`w` of them, asked of the
pool without claiming it). The terms are the concept's (5.3): the device's fixed part `F_d` (its launch and a move's
latency) and its cost an element `c_d` (its whole time, as the offer computes it, less `F_d`, over n); the host's `F_h`
(calling `w` helpers, `rate.help_at` at `w + 1` threads) and `c_h` (its rate at `w + 1` threads, over n); and the
moves home of what of the host's part lies on the device, `h` an element of it, which come before the device's launch.
The device takes `(c_h n + F_h - F_d) / (c_d + c_h)` elements, cut where the granules of every operand and of the
result begin (a map: the element nearest; in the scheduler's shared memory a map whose second operand or result lies
otherwise in its granules than the first, a trim of a row, has no such place and is not divided, since a granule both
sides use would move under both; on the host's memory nothing moves, and the cut is the result's), or at the nearest
start of the tree's nodes of at most `max (16384, n / 64)` elements (a sum). It is divided where `0 < k < n` and
`T + F_split < min (F_d + c_d n, the host's whole)`, `T = h (n - k)` and the later end of the two sides at that cut (a
sum's device part is one launch for each whole subtree left of `k`) and `F_split` the division's own cost
(`rate.split_lat` of the device's record, else the host's); otherwise the computation goes whole to the faster side as
before. Each class of computation (its skeleton and kind) keeps the run's history: what its last division measured
over what the model predicted scales `c_d` and `c_h` (and the whole times they are weighed against) for the next one,
between an eighth and eight times; the host's side is timed exactly, the device's only where it ended after the
host's (else only bounded from above). A decision that keeps a class whole moves its corrections a quarter of the
way back to 1: what keeps it whole measures nothing more of the side left out, and a division that a passing delay
made slow would otherwise keep the class whole for the rest of the run. `PA68_VEC_TUNE=split=never` divides nothing;
`split=SHARE` (0 < SHARE < 1) divides wherever a computation may be divided, at that share, whatever the model says
(the tests); `split=model` is the default.

The order: what of the host's part lies on the device comes home first, its own granules only (the scheduler's moves,
waited for); the head is planned (its moves, pins, and the collection a full device asks for) and launched; then the
pool's helped computation is claimed and the host's part runs while the device computes; the helpers are let go; only
then does the caller park for the device, and the scheduler's rules run behind the head as behind a whole computation.
Between the claim and the end of the run nothing parks, collects or jumps, and the layer's collections are no
cancellation points (a cancelled task stops at its next poll behind the offer), so the layer gives back what it holds
on every way out; no program can time either (a cancellation owed in the microseconds the layer collects), so
`tests/tools/claims-check.py` reads both from the source (`make check-coexec`). A sum's cut, a node boundary, lies 16
bytes into a granule of the row (where the collector's block begins), as every node boundary does: that granule is the
host's part's (it comes home with the tail, the plan takes the head's granules below it), and the device's last node
reads its few elements there as the driver moves them, once. That is one fault of the device a divided sum, which the
model does not count apart: its fixed time and a granule at the faults' bandwidth (`shared.fault_lat` and
`fault_in_bw`, on the RTX 4090 0.15 ms and 64 KiB at 6.1 GB/s, 11 µs).
The host's part is the runtime's kernels (`rt/c/pa68simd.c`; a sum's nodes by the sim's exact tree, which is
PARALLEL's), which give what the library's text gives element by element and node by node; a sum's nodes are added in
the tree's order with the library's checks, so the bits are the whole's whatever the cut (`tests/vec/split/split_sums`:
rows of unlike magnitude, zeros of both signs). An element either side would not give ends the computation as a whole
one's does: the library's text does it, and fails at its own least index (`fail_split_head`, `_tail`, `_both`, `_sum`).
A device that fails, is late or is lost ends it as an offer's whole computation does.

The host's part is the pool's helped computation (`rt/c/pa68par.c`): X13's long copy generalised into one routine of the
pool for any computation of slabs, of which the long copy is the other client. `pa_x_help_claim` makes the one helped
computation the caller's and yields the workers idle or looking for a task (a worker in its search for `search_ns`
after its last task may be called: it sees the call and comes; without it a loop of offers whose host side is the
library's own finds its workers still looking at every next offer, and none idle), or -1 where another helped
computation is under way or the pool has one worker; the share is then computed for the caller alone, and its slabs are
its own. `pa_x_help_run` calls up to `w` of them singly, and the caller and those that come take slabs by a counter;
the caller never parks while a helper works, so no collection starts meanwhile; a helper called and not yet come is
revoked, never waited for (it may be held at its wake-up by a collection that waits for the caller); a slab whose work
refuses ends the taking, and a slab taken behind the refusal is not begun. A worker that comes leaves the count of the
workers searching for tasks, and where a push counted on it while it looked another worker is woken, so that a task
pushed during a run is taken by an idle worker; a computation bound by memory binds a helper to its chiplet where it
comes, not where it is called. The helpers run no compiled code and touch only their ranges. `tests/native/help_test.c` holds
it to that at 2, 3, 4, 16 and 128 workers (`make check-workers`): every slab once, a refusal, one helped computation at a
time from two futures (and a long copy beside a claim done alone), a collection waiting for the caller when it calls
(the helpers cannot come and are not waited for), one asked for while helpers work (it runs only after the run), and
helped computations again and again beside trees of `DPAR` groups (the workers called are idle or looking between the
trees' tasks); `help_test ROUNDS looking` calls a worker still looking for a task and has it come, `help_test
ROUNDS swallow` pushes a task the moment a looking worker is called and has an idle worker take it during the run, and
`help_test ROUNDS bound` has the long copy call a looking worker that finds a task first, and the task run on every
processor the program may use.

The two terms are facts of the host's record, measured by `pa68devices --measure host` behind the rates
(`rt/c/pa68devhelp.c`, with the runtime's own pool and sim): `rate.help_at`, what a helped computation of 64 slabs of
5 microseconds a participant takes beyond its slabs' time shared by `w + 1`, the median of nine with the workers
asleep at each call, in microseconds at 1, 2, 4, ... threads (0 at one); and `rate.split_lat`, a computation of 2^20
elements divided between the sim's thread and this one at the share of their measured rates, the median of fifteen
runs less the later of the two parts alone, in seconds. On the machine of 0.5.0, beside other work: calling helpers
9 to 14 microseconds at two threads, 21 at four, 25 to 27 at eight, 39 to 41 at sixteen, 72 to 89 at 32 and 200 to
280 at 64 (they come one after the other); the division's own cost on the sim 0 to 3 microseconds (the meeting; from
2^21 elements on, two threads on the same memory slow each other, which is no fixed cost and which a device with
memory of its own does not have). These fixed costs do not keep the division from paying on the library's shapes:
balanced sides gain about `c n / 2` less them, from about 6 x 10^4 elements with the caller alone and 8 x 10^5 with
eight threads. What keeps it from paying on this machine's GPU is P9's: for one operation an element the two sides lie
13 to 60 times apart (a row on the host is the cores', a row on the device the device's), so the model gives the whole
to one side there; the division pays where the sides are close (a host of few cores, a faster link, an integrated
device).

`tests/tools/sched-check.py` makes every division again from the model (the facts of the adoption: `devfacts`,
`hostfacts`; the moves the model read: the scheduler's line `moves tag=T`, made again from the beliefs; the history
from the measured ends of the class's last division; taken from the log as facts of the run: the workers at the claim,
the pool's count, the operand's address, the times measured): the whole times, the terms, the share, the cut, the
decision, the run's nodes and the corrections must be what the lines say. `tests/tools/coexec-check.py` (`make
check-coexec`) is P9's table on the sim by the wall clock: the record's `[host]` section calibrated from what the
programs take on the host alone at one and two workers, the device a record on the host's memory that sleeps its
modelled time (`sim.sleep`: since X177f a job sleeps what its model says less what it took by itself); where the
device takes one and a half (one worker) or two (two workers) times the host's time, the model divides and the
divided run must take at most 0.9 of the faster side alone (the median of seven rounds, each variant run three times
a round and its least taken: programs beside the check slow a single run by up to two fifths; the map of 2^22 elements
and the sum of 2^24, rows beyond the caches: a sum of 2^22 read one row as large as a chiplet's L3 and its time went
with what else ran there; on a quiet machine the map took 0.69 and the sum 0.59 at one worker, 0.31 and 0.68 at two,
beside 64 spinning processes 0.81, 0.60, 0.16 and 0.64;
the model's own figure at one worker is 0.6: two threads stream the same memory, and a map's result is fresh pages),
and three offers in four at least must be divided over all the model's runs, and the device alone must take at most
1.2 of what its record says (the sim's sleep is what the cases stand on; 0.99 to 1.06 measured, a sim that sleeps its
model's time on top of its own computing took 1.25 to 2.2); where the device is a thousand times
slower, the model gives the whole to the host and the run must be within 1.08 of it (1.02 and 1.01 there quiet, 1.02
and 1.03 beside the spinning processes). With every processor taken neither the division of a sum (an offer of 0.6
ms waits for two more threads to be woken) nor its absence gains much. It does not see `F_split` (a few microseconds on
the sim; P9's 0.25 ms is a real device's, X177g's), which sched-check judges instead. `tests/tools/vec-check.py` runs
`tests/vec/split` divided at a share given and by the model of `split.rec` (shared memory), `split_unified.rec` (the
host's memory, also through C) and `split_dear.rec` (a division's own cost of a second: never divided), at 1, 4 and 128
workers and under the collector's stress, with a device lost, late and broken at its second launch, and a map whose
host part lies on the device (`split_home`: it comes home by moves, the host takes no fault); every run's log goes
through sched-check.

Not divided in this release: a computation cut into pieces (beyond the budget), a device with memory of its own (M0
copies), and a computation offered from a thread while another helped computation runs (its host part is the caller's
alone, its share computed so). The first offer of a program whose pool has not started finds no worker idle.

## The bodies of `DPAR FOR` loops

Which bodies of `DPAR FOR` loops a device can run is decided by the compiler (`DEVSUBSET`, `doc/ir.md`, V7a) and written
into the table of sites (format 3, `doc/native.md`); `pa68ir --vec-bodies` shows it. Since V7b a program compiled with
`--vec` (any list but `none`; `pa68c`, `pa68nc`, and `pa68i --native` for every attempt) carries an *entry* for every
loop whose body is eligible (`pa_vecbody` in `rt/c/pa68vec.h`: the loop's position, the texts, the formats the body
needs, the kind and bytes of its result's elements, the record of a chunk capture by capture, its profile), and the
native emitter makes the loop's row of results with `pa_x_vec_new_row_d` and runs the loop with `pa_x_dpar_for_dev`. The
result lies in the shared domain of the device that places where the scheduler gives it room, except where it is smaller
than that device's `shared.min_shared`, the loop runs under `offload=never`, or the model gave the rest of the same loop
to the host at about its length (a loop more than twice as long is offered again): there it is made on the heap, because
fresh pages of shared memory cost a loop that runs on the host up to its own time again; and where a row the body reads
lies where the device does not reach it (a local row, a row of the heap on a device that keeps its own memory): the
layer asks that before it makes the result, from the loop's record of captures, which the emitted code makes first. The
loops the model gave the host are a table of 1024 places by the entry's address (open addressing from the top bits of a
multiplicative hash, at most 32 places looked at): 64 loops of one shape side by side are 64 entries, noted at some 64
to 70 places (the report counts them). Without `--vec`, with `--vec=none`, for a body that is not eligible, through C
and in the interpreters nothing of this exists. With an entry and no device that runs bodies attached the loop is what
it was: one load of `pa_vec_bodies` and a branch. What that costs a loop was measured on the tree that lands (the
review's table, `build/validation/v7b/review_rerun/timing.py`: the cost of a loop as the difference of runs of R and 2R
loops, both builds interleaved in seven rounds under the heavy lock, the median of the rounds, against the build of main
before V7b): with nothing attached, and with a device attached that runs no bodies, a loop of 1 to 10^6 iterations at 1,
4 and 16 workers costs what it cost before (0.91 to 1.14 times, the table's scatter: main against itself beside a device
that runs no bodies, 0.92 to 1.09); beside a device that runs bodies and whose model gives the loop to the host, a loop
with one worker costs 59 to 140 ns more at 1 to 100 iterations (its first chunk measured and the layer asked; 129 ns at
100 in the review's table) and nothing measurable at 10^6, with four and sixteen workers 0.98 to 1.17 times. Eight loops
of 200 000 iterations side by side that the model gives the host cost 1.02 to 1.17 times what they cost before (1.29 to
1.75 times while the table of declined loops took the low bits of its hash), and a loop of 10^6 iterations over a local
row 1.02 to 1.08 times (1.99 to 5.64 times while its result was made in shared memory).

Where a device that runs bodies is attached (OpenCL by the body's OpenCL C text since V7c; the sim with `sim.bodies =
host`, `openclc` or `strict`;
`pa_vec_bodies`, raised with `pa_vec_on`), the worker that creates the loop measures its first iterations as it does
with several workers, also with one (`PA68_MEASURE_NS`), and offers the rest to the layer (`pa_x_vec_body`); a device
that runs no bodies changes nothing for a loop. The layer asks in order: `offload=never`; a device that runs bodies and
is not set aside; one that does every format the body needs exactly (as for the library's kernels); whether every
captured row's elements and the result's lie within one block of that device's domain (the reach of design 4.4: a row of
the heap, or a result made on the heap, is not launched; a row a C function that may wait was lent is the copy the
loop's creator made, X82, and lies on the heap); under `offload=model`, whether the device's time (its launch, the
scheduler's moves, the iterations at the body's mix of operations scaled by the host's measured cost of one) beats the
rest on the host's workers by the margin; and whether the scheduler finds room for the working set (every captured row
whole, read, and the result's part, written; a working set beyond the budget goes to the host: no pieces). Then the body
is launched (the scheduler's log has `body k=... n=... first=... site=...` behind the plan; `sched-check` has its rule)
and the launching task waits parked; a launching `PAR` constituent holds the others, as one that computes on the host
does. A launch that ends with its flag set gives the rest back: the host runs it as it would have (cut into chunks; with
one worker as one chunk in place), writing over whatever the device wrote, so the values, the failure and which failure
the program sees are the host's. A launch that does not end within `launch_limit` (or whose device is set aside while it
waits behind another) or fails is given up, and a given-up launch reads and writes nothing the program holds: it keeps
its record, the blocks of every row it reads and its result row until the device has ended it (in a root, given back
when the layer sees it ended), and the program gets a row of the host's for the loop's result, with the first chunk's
elements copied, into which the host computes the rest. So a device that runs such a launch later reads storage that
lives and writes a row nobody reads; the frames a launch reads by name are static (the constants of the standard
environment). A device lost during the offer (D89): the program gets a row of the host's and the host computes the whole
loop again (the first chunk's elements may have lain on the device; the bodies are pure, so the loop's own result is no
value the program held: D88's fallback); a captured row whose only copy lay on the lost device ends the program as D89
says. The report (`PA68_VEC_VERBOSE=1`) has a line `bodies N:` with what became of every loop the layer was offered, the
iterations done on a device and computed again behind the flag, the results made in shared memory and the rows of the
host's given for a launch given up or lost.

The thread that runs a body as a device would (the sim's host form) has a worker's stacks: a machine stack of 256 MiB
with a guard of a MiB below it, and a data stack of 1 GiB for the variables of the body (`sim.stack`, `sim.data_stack`
give less). Every failure on it is the launch's flag and nothing there ends the program: an iteration's, the end of the
data stack, the end of the machine stack (the runtime's handler for faults returns to the runner where the fault lies in
the guard of that thread's stack). The end of a program waits for no launch nobody waits for (one given up, one of a
future nobody awaits): the sim's report counts behind a body it runs as things stand and says so, and its detach leaves
a thread that runs a body to the process's end. The layer collects (for the scheduler's room, at the stress points) only
where native code collects: a word the start of a natively compiled program and of a compiled session set
(`pa_native_collects`), never a program through C, whatever objects of the runtime it links.

The sim's host form (`sim.bodies = host`) runs a body on the device's thread with the program's own code
(`pa_x_device_run` of the pool: a task record of kind 2 over the iterations, a data stack of the thread's own, no poll
that collects, a failure that returns to the runner), over the device's view of every captured row and of the result
(their granules moved there, counted and modelled as for the library's kernels), and sets the flag where an iteration
fails or a real result is no number. It is the test device of the path: its values are the host's by construction, so
what it shows is the path (the reach, the plan, the wait, the flag, the redo), not a device's arithmetic, which the
texts of V7c and V7d bring.

The texts (V7c). With `--vec` the native emitter writes, beside the entry of every eligible body, its OpenCL C text
(`src/backend/openclc.a68`, module `OPENCLC`; the entry's `openclc` and `openclc_bytes` in the executable's read-only
data, bit 16 of format 3 in the table of sites; `pa68ir --vec-texts` prints it). The text holds the body routine as a
device function and a kernel `pa_vecbody` whose eight parameters are the same for every body: the launch's copy of the
argument record (`__constant`), the base of the captured rows' elements, the result's part, the flag word, the first and
the last iteration, the control of the first and the step; each work-item takes iterations by the grid's stride and
calls the function with the iteration twice, so the body's own chunk loop runs once a call. A captured row is its
descriptor in the record (the runtime's row of n dimensions, {data, off, lw[n], up[n], st[n]}: `doc/cabi.md`), whose
data field the launch's copy holds as the row's offset from the base: the text forms an element's place as the host does
from the descriptor, in unsigned arithmetic, behind the test of every subscript against its bounds under every check set
(no launch reads beyond its rows, whatever a descriptor says). What the text computes is the host's value where the
host's value is a plain value of its own formula, and the flag elsewhere: a check of the body's check set that fails, a
division by zero, ENTIER, ROUND or SHORTEN beyond the result's integers, REPR beyond the characters, a subscript beyond
its bounds, every NaN a real operation makes, LENG and SHORTEN of reals included (and every value that is not finite
under the real check); integers compute in unsigned forms, an operation of binary32 operands with a binary32 result in
binary32, everything else in binary64 (`cl_khr_fp64` where a double stands in the text). The text begins with `#pragma
OPENCL FP_CONTRACT OFF`; it is built with the kernels' options and `-w`, nothing else (`tests/tools/devtext-check.py`
holds the string to the kernels' and `-w`). Without `-w` NVIDIA's driver writes the count of its compiler's warnings on
the process's error stream itself ("2 warnings generated." for the first form of the helpers, which tested the check set
as a constant: clang's warning of a constant operand of `||` in `pa_rf` and `pa_rd`, which changed no meaning; the
helpers are written for the body's check set now, and no text of the tests draws a warning). Nothing of a body's build
log reaches the program's streams on any path: the OpenCL backend does not read it (its report says the driver's
status), and the sim's C compiler writes its errors into a file of its own, which the sim removes. On a text it refuses
NVIDIA's driver writes "1 error generated." on the process's error stream all the same, which no option stops (it takes
no option of clang's, `-fno-caret-diagnostics` included): a refused text is a defect of `OPENCLC`, against which the
judges hold every text (compiled as C, through the double, on the device).

On a device with memory of its own (NVIDIA's OpenCL: buffers) a captured row reaches the device where its elements lie
within one block of the collector, of any domain: the layer packs every captured row's range into one buffer (each at a
multiple of 16), rewrites the data fields of its copy of the record as those offsets, asserts on the host before the
launch that each row's places from its rewritten descriptor are exactly its range in the buffer (a failing assertion is
the outcome "places the layer refused" and the host's work, never a launch), copies the rows and the record, and the
launch copies the result's part home; a launch given up keeps its three buffers with what it reads. The model counts the
copies at the record's `rate.copy_in_bw` and `rate.copy_out_bw`. The program of a text is built at the first launch of
its entry on a device that the model chose (never for a loop the model gives the host), while the creator is parked (a
collection runs beside the build: the report's "collections beside the build of a text"), and a second worker that
launches the same entry meanwhile waits for it, parked as well. A device's table of programs grows by doubling, without
a bound of its own. A text the driver does not take is the outcome "a text the driver did not take"; a build refused for
want of memory (the table's, or the driver's) is "memory refused", and a later launch builds again; in both the host
runs the body and the device stays. Fine-grained shared memory through OpenCL (SVM) is not used: NVIDIA's OpenCL has
none, and no device here offers it.

The sim runs a body by its text where its record says `sim.bodies = openclc`: the text compiled as C behind
`rt/c/pa68vec_oclc.h` by the system's C compiler (`PA68_SIM_CC`, else `cc`; started by `posix_spawn` with a time limit,
in a directory of its own under `TMPDIR` that its detach removes, once a text in a process, at the first launch the
model chose, as OpenCL builds; its table of texts grows by doubling), run as three work-items one after the other. The
functions of the text are `<tgmath.h>`'s there, so that a binary32 argument takes the binary32 form as OpenCL C's
overloads do (behind `<math.h>` binary32 ROUND rounded a half towards zero: the review of V7c, F1); in shared memory
over its view (the record's data fields rewritten as offsets from the least of the rows' views), with memory of its own
over the layer's buffers. With `sim.bodies = strict` every element access of the text is held to the launch's places and
a signed overflow traps. The OpenCL driver double (`tests/native/fakeocl.c`) compiles a body's text the same way, holds
every element access to the launch's buffers, and models NVIDIA where the pragma or the option is missing (products and
sums fused, binary32 divided by a reciprocal).

What it costs: a compilation with `--vec` writes 3.5 to 6.6 KB of text a body (the median 4.6 KB over the 167 texts of
the tests' bodies); a run pays the build of a text once a device: on the RTX 4090 with NVIDIA's OpenCL (620.73.04) about
40 ms a text where the driver's compute cache does not have it, 0.8 ms where it does (three rounds, a fresh
`CUDA_CACHE_PATH` a round, which NVIDIA's OpenCL reads too).


A body with an instruction that `OPENCLC` has no form for has no text (none of the tests has such a body).

## The OpenCL backend

`opencl` attaches OpenCL's devices (`rt/c/pa68vec_opencl.c`, release 0.5.0). The backend loads `libOpenCL.so.1` (the ICD
loader, which finds every vendor's library by its `.icd` file) through the system layer, only where the list names the
word; the entries it calls are declared in the file from the OpenCL specification (no header of Khronos's or of a
vendor's). Attaching asks every device of every platform for its record: its name, vendor and kind, its UUID
(`cl_khr_device_uuid`; a device without one gets one made of its name, its driver and its place), the PCI address
(NVIDIA's query), the OpenCL C version, the formats as their configuration bits announce them, its memory and its
limits; it makes a context and two in-order queues of its own (the launches' and the transfers') and builds the program (the kernels' text of
`rt/c/pa68vec_kernels.c` with its options). No kernel runs at attach: the kernels run first in `pa68devices`, in a
child of the program with a time limit (below). A device without `cl_khr_fp64`, or whose program does not build, is
set aside. Building the program took 131 ms the first time on the machine and 3 to 9 ms later (NVIDIA's OpenCL keeps
its own cache: the layer keeps none).

Memory: the device's own (M0), buffers with copies around each computation; NVIDIA's OpenCL offers nothing else (its
coarse buffers are copies the library keeps). OpenCL tells no free memory: the budget's default is taken from the
total. A buffer the driver refuses (at `clCreateBuffer`, beyond the largest allocation, or at the first kernel that
uses it, as NVIDIA's does beyond the device's memory) is memory refused: the work goes to the host and the device
stays.

The kernels (`rt/c/pa68vec_kernels.c`, OpenCL C 1.2) compute what the runtime's host kernels compute, bit for bit:
`ROWS`'s operations on `REAL` and `INT` rows, `WIDEN`, `ENTIER`, `ROUND`, and `PARALLEL`'s sums by the library's tree.
The rules that make them so, each named in the file where a defect would break it: `#pragma OPENCL FP_CONTRACT OFF` in
every text (no product followed by a sum is fused), the option `-cl-fp32-correctly-rounded-divide-sqrt` and no other,
integers in unsigned forms (they wrap) with the host kernels' tests of overflow, and the tree formed by no other
association (a work-group sums a node of at most 512 elements, its bottom one element or two an entry, its levels
pairwise in local memory, every value read before a barrier and written behind it; the roots, a complete tree, by the
same kernel again). An element the device would not give (a NaN always, whose bits are the device's; a result that is
not finite under the real check; an integer that leaves the integers under the check of overflow; an `ENTIER` or a
`ROUND` beyond the integers) raises the launch's flag word, and the library's own text does the computation.

A launch fills the flag word (behind the last copy to the device, by its event), queues the kernels and behind them, on
its queue, reads of the flag word and of a result of memory of its own into pinned staging (buffers of
`CL_MEM_ALLOC_HOST_PTR` the device maps once and keeps; one is in use from its launch to the wait that has seen its reads
end). The wait polls the last read's event (spinning for 300 microseconds, then sleeping, the sleeps doubling from 20
microseconds to a millisecond, never beyond the limit the layer gives), reads the status of every command of the launch
(an error of a pass that is not the last is the launch's: OpenCL leaves what follows a failed command to the
implementation), and takes the flag and the result from the staging. NVIDIA's OpenCL does a transfer between a buffer and
the program's (pageable) memory within its call, behind everything its queue holds: such a read queued with the launch
would hold the launch's call, and one queued at the wait on the launches' queue would wait for another offer's kernel
queued behind it; a read into pinned memory is queued and returns. Where no staging can be had (64 buffers in use, or the
driver refuses one), the reads go on a second queue of the device's own, the transfer queue, once the launch's end has been
seen, by reads that do not block, whose last event the wait polls within what is left of the limit. The copies to the
device go on the transfer queue too (on the 4090 a copy of 64 MiB from the program's memory returns from its call in a
millisecond there while another offer's kernel runs). NVIDIA's release of a buffer waits for every kernel the context
runs, from whatever queue (on the 4090 a launch's flag word released at its wait took all of another offer's 0.84 s
kernel): the buffers the backend no longer needs (a launch's flag word, a tree's roots, memory of its own the layer frees)
wait in a list and are released when the last kernel, copy and read queued have been seen ended, at the next allocation,
launch or look at the whole queue. A look at the whole queue (the layer's reap) asks the events of the last kernel, copy
and read queued, never a new marker (NVIDIA's markers are not seen ended for a long while), and is not counted late. On
the RTX 4090 a launch over one element and its wait, a result's copy included, take 18 microseconds (45 where the reads
go behind the end on the transfer queue). What the driver answers: success; memory refused (`-4`, `-5`, `-6`,
`-61`), and the device stays; any other error, and the device is set aside (nothing is lost: the host holds every
value); a launch not ended within `launch_limit`, and the device is set aside. A device releases its queues, program
and context only where it never ran nor copied anything (one not selected, or reached twice): a release waits for its
queue, and at the program's end what the process holds goes with it (spec 8.9). The arguments of a launch and its enqueue are held together by a lock of the device's
(`clSetKernelArg` is not safe between threads on one kernel).

Its verification (`rt/c/pa68vecverify.c`, one routine for every real backend, run by `pa68devices` through the
backend's own entries, so that what is verified is what the layer will use): a copy there and back (M0); every element
function over 65 536 elements of every class of value (zeros of both signs, subnormal and normal values, the ends of
the ranges, infinities, NaNs, halfway cases, the integers' ends) against the host kernels, bit for bit (a NaN as a
NaN); the tree at 95 lengths around every boundary of its nodes with values of unlike magnitude, where another tree
gives other bits; the flag (an infinity under the real check and without it, a NaN, an overflow under its check and
without it, each integral operation's overflow, the first overflow of a sum in each pass of trees of two and three
passes, an infinity in a sum's last pass, `ENTIER` beyond the integers); and binary32 (a quotient, a product below the normal range, a product
followed by a sum), which is how a dropped option or contraction shows, no element function of this release being
binary32. `pa68devices --verify` adds a map beyond the grid's limit (2^24 + 3 elements, every
thread taking a second turn) and a tree of four passes (2^27 + 1 elements), 0.4 and 2 GB: not in the verification of
the program's child, which keeps to a small storage. It finds `binary64 = native` where every real kernel agreed, the binary32 keys, M0, and passes or fails (an
integral kernel or a flag that disagrees fails the device). It measures the launch's latency (one element), the
copies, the device's bandwidth and the rates of binary64, int64, conversions and binary32 by rounds of a chain. On
the 4090 it takes 0.6 s and finds every kernel exact; it measured 18 µs a launch, 12.6 GB/s each way, 812 GB/s on the
device. The backend's version names its program (a hash of the text and its options): facts verified with other
kernels are not taken.

What an offer costs through OpenCL on the 4090 (natively, `offload=always`, a call of `sum_real` or of `a + b` on `VEC`
rows of n elements, microseconds a call against the host's kernels with nothing attached, one worker;
plan/scratch/x176/bench.py):

| n | `sum_real`, host | through OpenCL | `a + b`, host | through OpenCL |
|---|---|---|---|---|
| 1 000 | 0.3 | 83 | 0.3 | 100 |
| 100 000 | 21 | 177 | 29 | 451 |
| 1 000 000 | 207 | 1 023 | 757 | 2 997 |
| 10 000 000 | 6 543 | 8 366 | 6 827 | 26 432 |

No offer of this release pays on this machine through OpenCL: the operands cross the bus at 12.6 GB/s for one
operation an element, where one of the host's cores alone reads its memory at about 47 GB/s (the concept's table 2
said so, P3). The
cost model (`offload=model`), given the host's rates, sends none of them there; what pays on such a device is work of
many operations an element (the device emitters' bodies, 0.6.0) or rows that stay in a device's memory (CUDA's managed
memory with the scheduler).

`tests/native/fakeocl.c` is a driver double of OpenCL, a `libOpenCL.so.1` of the tests' own found first through
`LD_LIBRARY_PATH`: it answers as the specification says, with one device whose memory is the host's, computes each
kernel by name with a model of it, does a transfer of the program's memory within its call behind what its queue holds
and queues one into pinned memory (as NVIDIA's OpenCL does), keeps every buffer it handed out and aborts with "STRICT"
where a kernel is given anything else, a buffer is made over the host's own memory (a device given the program's own
memory: HMM), a buffer is released while a command of the context has not been seen ended (NVIDIA's release waits for
every kernel the context runs) or the program's memory is transferred on a queue whose kernel has not (NVIDIA's transfer
waits for it within the call), and does what a real
driver does now and then (`PA68_FAKE_DRIVER`: no device, no binary64, a program that does not build, refused memory,
the `-4` at a first kernel, one command that fails alone, one that never ends, events seen ended only 2 ms after their
commands, wrong arithmetic for the verification to find). It also does what NVIDIA's OpenCL does without the pragma or the
option (fused, divided by a reciprocal). So the backend's dealings with a driver are tested on every machine; the
kernels' own text only on a device.

## The CUDA backend

`cuda` attaches CUDA's devices (`rt/c/pa68vec_cuda.c`, release 0.5.0). The backend loads `libcuda.so.1`, the driver's own
library, through the system layer, only where the list names the word; nothing of the CUDA Toolkit is used (no header,
no compiler, no library of it): the entries it calls are declared in the file from the driver API's documented
interface, and its kernels are PTX text (`rt/c/pa68vec_kernels.c`, behind the OpenCL C) that the driver compiles. Attaching
asks every device for its record (its name, UUID, PCI address, `sm`, the managed memory it announces, the memory free when
it is attached, its limits), retains its primary context, makes two streams of its own (the launches', run in the order
they are queued, and the copies', which a launch waits for by an event), has the driver take the PTX (36 ms the first time, a fraction of a millisecond with the driver's cache) and
takes a pool of flag words in pinned host memory. No kernel runs at attach. The device's `pageable_memory_access` (the
host's own pages reached by the device, HMM) is read and never used: the first kernel over such pages deadlocked this
driver's fault handler (P2, Q5); the selector `hmm` stays recognised and does nothing. Every entry runs between
`cuCtxPushCurrent` and `cuCtxPopCurrent`, so that a program's own use of CUDA through `NEST C` on the same thread finds
its current context as it left it.

Memory: CUDA's managed memory (M2) where `pa68devices` verifies it: a managed row the host writes and a kernel reads and
writes, the host writing and reading another while a kernel runs, fresh managed memory zero where the host and where
the device touch it first, and `write(2)` and `read(2)` on managed pages that lie on the device. Then the device's
domain of the collector takes its arenas from `cuMemAllocManaged` (each at a multiple of 256 KiB, as the driver gives
them; a managed arena costs 5 to 9 microseconds, its pages taken where they are first touched), and `VEC` storage lies
there by D89's default. The driver moves managed pages under host faults and system calls by itself, so nothing is
protected and nothing is brought home before a C function (the sim's `home` and the word `pa_vec_away` are the sim's).
What the collector asks of the device's memory, measured on the 4090:

| | the host's `memset` | the device's |
|---|---|---|
| clearing 32 MiB that lie on the host | 1.6 ms | 4.4 ms (the pages go to the device) |
| clearing 32 MiB that lie on the device | 6.4 to 7.2 ms (they come home by faults) | 0.026 ms |
| the next first touch of 32 MiB discarded (`cuMemDiscardBatchAsync`), and without the discard | 18.7 ms where 7.2 | a kernel's write 11.9 ms where 0.02 |

So the collector's clearing and poison (`fill`) is the host's `memset` (a freed block's pages lie where their last user
left them, for a program's rows and the results it read the host), and a block that a collection frees is not
discarded (a freed granule is handed out again first, and a discarded one costs a fresh fault at its next first touch
on either side). Where pages lie is not asked of the driver (`resident` answers 0: that belief is the scheduler's to
keep), and the scheduler's entries `where` and `advise` are not given (below). `cuda:copies` takes the device's own memory with copies around each computation (M0), and so does a program
compiled through C, which has no collector.

The kernels are the OpenCL kernels' twins in PTX for `sm_60` (PTX ISA 6.0, which every driver since CUDA 9 takes; the
backend needs a driver of CUDA 9.2 or later: it takes each entry by the newest name it knows and by the older name where
that is missing, and `cuMemPrefetchAsync_v2` of 12.2 only to measure the moves of managed memory; a driver without an
entry the backend needs is no device, and the report says which), one entry an operation: arithmetic only in the `.rn` forms (a plain `mul` followed by an `add` is fused by the driver's
compiler, P4), never `.ftz`, `.approx` or `div.full`; integers in two's complement with the host kernels' tests of
overflow; the tree as P5's with its node's levels in shared memory behind a `bar.sync` each. A launch records an event
before and an event behind the kernels on the device's stream; the flag word is a slot of pinned memory the kernels
write. The wait polls the end's event as the OpenCL backend's does, then copies a result of memory of its own home on the
legacy stream, which waits for no other kernel (measured). On the 4090 a launch of one
element and its wait take 5 microseconds. What the driver answers: `CUDA_ERROR_OUT_OF_MEMORY` is memory refused (the
device stays); an uncorrectable error (`CUDA_ERROR_ECC_UNCORRECTABLE`) or a device no longer there
(`CUDA_ERROR_DEVICE_UNAVAILABLE`) is the device lost, and since no residency is known without the scheduler, every block
the program still holds in its managed memory counts as one whose values were lost (D89: `F-resource-exhaustion`,
status 71): the results of the device's own launches that the layer keeps are let go first, and a loss seen behind a
launch that was given up as late is met behind the next collection; any other error is a device failed and set aside, a
sticky error of its context included: after a kernel that traps (719) the host read and wrote every word of a managed
row the device had written, managed memory outliving its context.

Nothing waits for the device where the layer must not wait. Measured on the 4090: `cuMemFree` of device or managed
memory waits for every kernel that runs (6.99 s behind a kernel of 7 s), and a copy into the device from pageable
memory on a stream waits for the kernels queued there (6.9 s; on another stream 5 ms for 64 MiB, and a copy home on the
legacy stream waits for none). So the device's own memory, a tree's scratch, managed arenas the collector gives back
and flag slots behind queued kernels are given back only when both streams have been seen idle, at the next launch or
allocation and under the queue's lock (nothing is queued between the look and the free); the copies to the device go on
the copies' stream; and a detach releases the context and what was made for it only where the device never ran,
copied nor mapped anything (a device not selected, or reached twice): at the program's end what the process holds goes
with it (spec 8.9).

Its verification is the OpenCL backend's (`rt/c/pa68vecverify.c`: every kernel exact, the flags, binary32, the rates),
then managed memory as above, then its terms, measured on rows of 64 MiB (P7 scaled down): the moves by prefetch each
way and their fixed part, the moves by the device's and by the host's faults and the first fault's cost, and
`min_shared` (the fault's fixed part times the faults' bandwidth, the terms the cost model charges an operand in
shared memory: below it a block's move never pays). On the 4090 it takes 0.6 s and
finds every kernel exact and managed memory as described:

| term | measured | P7 |
|---|---|---|
| `rate.launch_lat` | 5.1 µs | 4.7 µs |
| `shared.move_in_bw`, `move_out_bw` | 12.9, 13.0 GB/s | 13.2, 13.1 |
| `shared.move_lat` | 8 µs | about 25 µs |
| `shared.fault_in_bw`, `fault_out_bw` | 6.1, 5.6 GB/s | 5.1 to 5.5, 4.4 to 4.7 |
| `shared.fault_lat` | 0.15 ms | about 0.3 ms |
| `shared.min_shared` | 0.57 to 0.9 MB in two measurements (the fault terms; 107 KB by the moves' terms before) | |
| `rate.device_bw` | 915 GB/s | 973 |

What an offer costs through CUDA on the 4090 (as for OpenCL: natively, `offload=always`, one worker, microseconds a
call; the `VEC` rows in managed memory, on the device after the first call; plan/scratch/x176/bench.py):

| n | `sum_real`, host | through CUDA | `a + b`, host | through CUDA |
|---|---|---|---|---|
| 1 000 | 0.2 | 118 | 0.04 | 443 |
| 100 000 | 24 | 113 | 29 | 3 074 |
| 1 000 000 | 198 | 112 | 785 | 677 |
| 10 000 000 | 5 801 | 212 | 6 634 | 6 726 |

A sum of a row that lies on the device pays from about a million elements (27 times the host's one worker at ten
million); below that its cost is its result of eight bytes, which lies in managed memory and is faulted to the device
and back (about 110 µs). An element-wise operation pays little or nothing on its own, and its cost is where its result
block lies: a block below the collector's 4 MiB comes from granules the host has filled (`fill` is the host's `memset`),
which the device faults in before it writes (1.2 to 13 ms a call at 0.8 to 4.2 MB, scattered), while a larger block is
mapped fresh and the device touches it first (0.7 to 0.8 ms at 4.8 and 8 MB; `build/validation/x176/b1/sizes.txt`).
Where results are made and cleared is the scheduler's (V11): a fill on the device for blocks whose pages lie there is
its first candidate.

A device reached through both libraries counts once (its UUID; the 4090's is the same through CUDA and OpenCL): the
view that works, CUDA's where both do (it has managed memory), whichever library the list names first; a view set aside
in one library (no binary64, a program or PTX not taken, a verification failed) does not hide the other's. A view is
asked for its facts only where it may be taken, and each library keeps its own facts' file of the device
(`UUID-LIBRARY.record`; the sim's `UUID.record`), so neither verifies the other's view again at every run.

Why CUDA gives the scheduler no `where` and no `advise` (X176e). The driver does not say where a managed page lies:
`cuMemRangeGetAttribute` gives the advice in force, the preferred location and the target of the last prefetch, which
stayed the device after the host's faults had taken half the range home, and the free memory `cuMemGetInfo` reports does
not follow the pages. What can be told was measured on the 4090 over ranges of 64 MiB (`plan/scratch/x176e/probes`; a
kernel reading a word a page: 0.035 ms where the range lies on the device, 7.1 ms where it is faulted in from the host):

| | measured |
|---|---|
| no advice | a page the host's page table maps (`/proc/self/pagemap`) lies at home and nowhere else, at every step tried; a page it does not map lies on the device, or nowhere yet (fresh memory) |
| a host's touch of one word of a granule on the device | the whole granule (64 KiB) comes home, its 16 pages mapped |
| a device's read or write of one word, a prefetch of a granule | exactly that granule moves; a prefetch moves exactly its range |
| a kernel's faults | take the dense part of their 2 MiB block along, fresh pages too: a read of 4 MiB from granule 37 moved granules 32 to 103 |
| read-mostly advice, a device's read or a prefetch to the device | the device gets a read copy, the host keeps its pages mapped |
| read-mostly, a prefetch to the host (R2 of X177's review) | the device's copy stays (a read of it 0.011 ms) |
| read-mostly given while the device holds the range, then the host reads (M8) | the host maps the pages and the device keeps its copy (0.027 ms); a host's write drops it (4.4 ms) |
| read-mostly withdrawn after a device's read or a host's write | the copies are dropped, the host keeps its pages |
| withdrawn where the device holds granules alone (M3) | they stay there; where the device wrote part of a range after copies were made, the rest was left mapped by neither side (a read of it 3.4 ms) |
| a device's write of one page of a granule with read copies (the review's F3) | that page alone collapses to the device: the host keeps the other 15 pages mapped, also after the withdrawal, while the device holds the page written alone |
| withdrawn and given again (64 MiB) | 0.053 + 0.007 ms, the copies dropped (the next device read 6.5 ms) |
| what advice costs | 0.028 ms for 64 KiB, 0.49 ms for 16 MiB; a withdrawal 0.006 to 0.016 ms |
| the page table read for 256 granules | 24.5 µs (`PAGEMAP_SCAN` and `mincore` agree page for page, and are no cheaper where the pages lie on the device) |

So an answer can be read on one side only: a page the host maps, where no advice was ever given, lies at home. A form
of `where` built on that and on a record of what the backend gave the device (X176e as first built) was wrong in three
ways the review found: behind a move home the device kept read copies the record had dropped (advice given while the
device held a granule, or a kernel's write under advice, then the withdrawal and the advice given again: M3, M8, R2
together); an answer read while a prefetch or a launch over the granule was queued took the host's mapping for the last
word, and the queued move then took the granule (at a lost device a granule only the device holds would count as at home:
a value silently lost, against D89); and under advice a granule is split between the sides (F3), so "a page mapped" is
no answer there. And what it costs, where it was right (the review's table, natively, `offload=always`, one worker, the
least of five; the scheduler as on main, and with the two entries):

| shape | the driver alone | the scheduler | with the entries | with / without |
|---|---|---|---|---|
| a sum of a row of 8 MiB, 20 times | 8.19 ms | 1.13 ms | 1.23 ms | 1.09 |
| the same, 128 MiB | 9.95 ms | 4.35 ms | 5.87 ms | 1.35 |
| the same, 512 MiB | 18.10 ms | 17.94 ms | 24.84 ms | 1.38 |
| a row of 8 MiB summed 60 times, the host writing an element in half its granules between the sums, the other half each pass | 120.4 ms | 111.4 ms | 146.5 ms | 1.32 |
| the same, in a quarter of its granules, the next quarter each pass | 65.4 ms | 54.6 ms | 159.4 ms | 2.92 |

Every plan asks `where` of every granule of its units (about 0.34 ms a sum at 512 MiB, 2.6 ns a page), and where the
host takes granules between the passes the return rule sends each home by a prefetch of its own and the next plan brings
it back (1948 prefetches home and 1963 to the device in the 60 passes of the last shape, where the scheduler without the
entries leaves both to the faults). One shape gained: ten sums of a row of 8 MiB with one element written between them,
8.4 ms against 13.6 (the host takes one granule, and only that one goes home). A sound `where` would read the page table
only where no advice was ever given, ask for every page mapped, and answer under the record's lock with the moves queued
counted, and would still have to show a net gain on these shapes: it is not built. The scheduler keeps its own belief
on CUDA's devices, and a lost device counts every block in use of its managed memory as lost.

`tests/native/fakecuda.c` is the driver double of CUDA, a `libcuda.so.1` of the tests' own (its device's UUID is the
OpenCL double's: one device reached through both): managed memory is the host's, the kernels are computed by a model on
a thread of each stream's own, behind the call, and it waits where the 4090 was measured to wait (a free until no stream
runs anything, a copy from pageable memory behind its stream, a context's release behind every stream; a stream's
destruction and a copy home wait for nothing); it keeps a stack of current contexts a thread, refuses an entry without
one and takes a stack of eight for a context an entry pushed and did not pop ("STRICT"). Strict memory: every pointer a kernel is given, every copy's device side and every prefetch must lie in a
block the driver handed out, else "STRICT" and an abort (a device given the program's own memory: HMM). It does what a
real driver does now and then (`PA68_FAKE_DRIVER`: no device, no managed memory, PTX not taken, refused memory, refused
device memory at first, a launch refused for memory or without resources (701), a sticky error and an uncorrectable
one reported by the event behind the kernel, one 1.5 s late, a launch that never ends, wrong arithmetic), fuses a
binary32 product followed by a sum where the PTX has a form without `.rn`, and is built twice more without the newer
names of entries (`cuda_old`) and without `cuDeviceGetUuid` (`cuda_ancient`). Its managed memory (X176e) is kept as the
4090 keeps it: a memory object mapped twice, the program's view and the device's; a kernel computes over the device's
view, and the granules of its operands leave the program's page table (the host's next touch faults them back), or, read
with read-mostly advice, are copied; a prefetch home keeps a copy, a withdrawal drops it, and advice given while the
device holds a granule keeps the device's copy where the host reads it (M8). Where it differs: a device's write under
read-mostly advice takes the whole granule (the 4090 collapses only the page written, F3), and a kernel's faults take
nothing of the rest of a block along. `pa68fake_cuda_truth` says per granule what the device holds, and
`tests/native/fakecuda_test.c` holds the double to the measurements step by step. Every advice must lie in a block the
driver handed out, like every prefetch ("STRICT"); `PA68_FAKE_DRIVER=advise:K` refuses the K-th advice.

## The CUDA Toolkit as a judge (X199, D113)

The runtime never uses the CUDA Toolkit (above: a user needs the driver alone); where it is installed (`CUDA_TOOLKIT`,
else `$CUDA_HOME` or `/usr/local/cuda`; 13.5 here) it judges the backend in the checks, and every part that needs it
says "not tried" where it is absent.

Without a device, in the whole check (`make check-cuda-tools`):

- `tests/tools/ptx-check.py` reads the PTX the runtime gives the driver (`tests/native/ptxkernels.c dump`, linked with the
  build's `pa68vec_kernels.o`): every floating-point add, sub, mul, fma, div, sqrt and rcp names its rounding, none is
  `.ftz`, `.approx` or `div.full`, no `mad` or approximation (this part needs no toolkit); and through `ptxas` and
  `nvdisasm`, for `sm_75`, `sm_80`, `sm_86`, `sm_89`, `sm_90`, `sm_100` and `sm_120`, the text is valid PTX (ptxas ends
  with 0 and says nothing) and its machine code with contraction allowed (`--fmad true`, the driver's default) is the
  machine code with it forbidden, function by function: nothing was contracted (the 53 fused multiply-adds of the
  machine code are the division's and the square root's own expansions, the same both ways). Measured with the planted
  defects: a multiply without `.rn` before an add with `.rn` is not contracted by ptxas (the text's judge finds it, the
  machine code is the same); without `.rn` on both, `pa_v32_3`'s product and sum become one FFMA.
- `tests/tools/cudah-check.py` holds our declarations of the driver's entries (`rt/c/pa68vec_cuda.c`, and
  `tests/native/ptxkernels.c`'s) against `cuda.h`, read with `__CUDA_API_VERSION_INTERNAL`, under which it declares every
  name the driver exports under that name (the older entries too: `cuMemPrefetchAsync` has other parameters than its
  `_v2`): every name the table looks up is declared, and its pointer has the entry's parameters as the machine passes
  them (each an integer or enumeration of the same size, a structure of the same size, a pointer to the same; a pointer
  to bytes where cuda.h has a structure, to void where it has a handle) and its result; every number of our enum is
  cuda.h's (the device attributes, the errors, the flags, the two options of `cuModuleLoadDataEx`, which the backend
  wrote as bare numbers before X199); our `CUmemLocation` is cuda.h's in size and in its fields' places: 76 assertions.

Each runs its own planted defects every time (`--self-test`: the `.rn` dropped from a multiply, from a multiply and
its add, a `.ftz`, a register never declared; a parameter of another type, one left out, a number changed, a name the
driver does not export, the older `cuMemPrefetchAsync` for its `_v2`), and `plan/scratch/x199/defects_x199.py` plants
them in copies of the sources themselves.

On the device, in `make check-vec-device` (on demand and in the nightly, never in a validation):

- `tests/tools/sanitizer-check.py` runs `ptxkernels bounds` under `compute-sanitizer`: every kernel of the PTX launched as
  the backend launches it, over buffers of exactly the elements each launch may touch (an operand's and the result's
  `[from, to)` an allocation of `to - from` elements, given as its address less `from` elements, so that a read below
  `from` or at `to` lies outside every allocation; the tree's input, scratch and root likewise; the flag word one word
  of pinned memory), from one element to beyond one grid: memcheck over 249 launches, racecheck and synccheck over the
  trees' 18 at up to 64 Ki elements, no error. Its own proof every run: the tree with the barrier between a level's
  reads and its writes taken out gives racecheck four hazards; with `--self-test`, a read one element beyond
  (`pa_real_1`'s first operand at the next element) is refused by memcheck as out of bounds. A planted text runs only
  under the sanitizer (`ptxkernels` refuses a text of a file elsewhere), and its read lies in the slack behind an
  allocation (8 or 8000 bytes, no multiple of 256): no access beyond our own allocations' pages. memcheck ends such a
  kernel with a trap, which the kernel's log records as an Xid 43 naming the process: the check reads the log's lines
  of the UVM driver and of Xid before and after, and allows only Xid 43 of the planted run's process (any other new
  line is "STOP", as for every GPU session); so the planted read beyond is run on request only, and the nightly's log
  stays clean.
- `vecdriver-check.py --sanitizer` runs every device configuration of CUDA again with each program (and the processes it
  starts) under memcheck: 128 runs of 18 configurations, natively and through C, with and without `--opt`, no error
  (31 s on the RTX 4090 with the driver 620.73.04).

`ncu` is not available (`RmProfilingAdminOnly: 1`, no sudo). Not judged: the OpenCL C kernels (NVIDIA's OpenCL compiles
them at run time, no tool of the toolkit reads them) and the driver double's own definitions of the entries
(`tests/native/fakecuda.c`, with types of its own).

What a host's fault on managed memory the device holds costs, measured with `nsys` (it traces managed memory's faults
and moves without administrator's rights here: `--cuda-um-cpu-page-faults=true`) and timed alone
(`plan/scratch/x199/hostfault.c`, `hostfault.sh`: an allocation of 64 MiB, and of 256 MiB for reads every 2 MiB, written
by the host, prefetched to the device whole, then read by the host; RTX 4090, the driver 620.73.04, HMM off):

| the host reads | faults | moved home | the host's time |
|---|---|---|---|
| one byte every 2 MiB (each a fault alone) | 3 page faults a read | 64 KiB a read, in two moves (the faulted page, then the rest of its granule; 0.9 to 5.6 µs each on the copy engine) | 25 µs a read (the medians of six runs of 32 and of 128 reads: 23.6 to 25.6 µs; least 17, largest 38) |
| one byte every 64 KiB | one a 256 KiB on average | the whole allocation, in moves of 4 KiB to 1 MiB (175 KB on average) | 9.1 to 9.6 ms for the 64 MiB: 7.0 to 7.3 GB/s (a read that faults up to 128 µs) |
| one byte every 4 KiB | the same | the same | 9.4 to 10.0 ms: 6.7 to 7.1 GB/s |

So `shared.host_fault_bytes` is a granule (64 KiB) where a fault is alone, and the dense part of a 2 MiB block around it
where the host reads on (as a kernel's faults take, above), and `shared.host_fault_lat` is about 25 µs a fault alone,
of which the moves are about 6 µs: a prefetch of the granule (`shared.move_lat`, 8 µs, and 64 KiB at 13 GB/s) costs about
half of it. The return rule charges a host's fault now as a granule at `shared.fault_out_bw` (5.6 GB/s on the 4090: 12 µs),
half of what a fault alone costs and a little more than a granule read in order (7 GB/s: 9.4 µs). Neither figure is a fact
of a device's record yet: the item that gives CUDA advice takes them (the roadmap).

## The simulated device

The sim (`rt/c/pa68vec_sim.c`) is the test device of every release. Its rule:
wherever its record says that a real device would behave otherwise than the host, it does, so that a layer that
ignores the record gives wrong values, loses them or waits.

A record file (`tests/vec/records/`) has the first line `pa68 device record 1`, one to four `[device]` sections and
optionally a `[host]` section, of lines `key = value [state]` (a value without a state is the device's announcement;
`#` begins a comment; a key no release knows is passed over). Besides the record's keys, the sim reads keys of its
own: faults injected at the k-th call or for good (`sim.attach = fail`, `sim.library = NAME`: the device is there only
where the system can load that library; `sim.verify = fail | hang`, `sim.attach_delay = SECONDS`, `sim.map_fail`,
`sim.alloc_fail`, `sim.copy_fail`, `sim.shared_limit`), how it behaves (`sim.zero = no`: fresh shared memory holds a
pattern; `sim.resident = device`: fresh shared memory lies on the device until the host touches it), and lies
(`sim.lie.KEY = VALUE`: the device announces VALUE and behaves by the record). `pa68devices --show FILE` writes a record
in its canonical form, which is what the tests hold as goldens. For the offers (X172d) it reads how it computes
(`binary64 = none`: binary32 for binary64; `binary32.denormals = no`: values below the normal range flushed;
`binary32.div = approximate`: a quotient by a reciprocal), its rates (`rate.*`, `shared.fault_*`: its modelled time,
which `sim.sleep = yes` sleeps: since X177f what the model adds less what the
job took by itself), and its faults at the k-th launch (`sim.launch_fail`, `sim.lost_at`: lost with every
granule on it, as a job of its queue behind what was queued before it: the call that meets the loss waits for
nothing, `sim.late`: it never ends, unless a loss is asked for), at the k-th move to the device (`sim.lost_at_move`) or
at every launch (`sim.busy = SECONDS`: it takes so much longer, behind its work).  Since X177b it
models what the scheduler decides against: its own memory (at most `memory.total` of granules on it; a move beyond that
sends home the granule it touched least recently, at `shared.thrash_bw`), the moves' own costs (a prefetch at
`shared.move_lat` and `move_in_bw` or `move_out_bw`, a launch's faults at `fault_lat` and `fault_in_bw`, the host's
faults at `fault_out_bw` on the host's clock, a read where the granule lies at `mapped_bw`, a host write to a read copy
at `dup_invalidate`), two engines (a move and a launch overlap where their granules do not), advice (read-mostly: a
granule the device reads becomes a read copy, the host keeps reading it; mapped: the device reads it where it lies) and
the entry `where` (exact; `sim.where = no` refuses it, the scheduler then keeps its belief alone).  Its report counts each
kind of move (since V7b, with `sim.bodies = host`, also the bodies of `DPAR FOR` loops in the host form, with
`sim.stack` and `sim.data_stack` for the stacks of its thread and `sim.lag = SECONDS`, a body's launch beginning so long
after the thread took it: "The bodies of `DPAR FOR` loops"). A launch runs on the device's thread: where the record makes the work exact, with the runtime's vector kernels
(which yield what the library's loops yield, and decline where those would fail), a sum by `PARALLEL`'s tree; otherwise
plain loops that compute as the record says, so that a layer that offers such a device work gives other bits. It
touches the operands through the device's view and moves their granules to the device (counted, modelled).

Its memory: buffers of its own (M0), within `memory.total`, with copies that its thread makes; shared memory (M2) as
one memory mapped twice, the program's view and the device's, with a table that says for every granule
(`shared.granule`, 64 KiB) where it lies. A granule that lies on the device is protected in the program's view; when
the host touches it, the runtime's handler for faults asks the layer first, the sim brings the granule home and the
instruction runs again. Both views are one memory, so no value goes stale: what the sim models is where a granule lies
and what moving it costs. One thing protection cannot model: a system call given a granule that lies on the device
fails (`EFAULT`) where a real driver would move the page. So storage goes home before code that is not the program's
may give it to the system: the backends count the granules that lie on a device (`pa_vec_away`), native code asks that
word before it calls a C function (and `pa_x_block_begin` before a call that may wait), and where it is not 0 every
granule comes home (the backend's entry `home`). The runtime's own transput gives the system no storage of the
program's (it encodes and copies into buffers of its own, where a fault brings a granule home), and a program compiled
through C has no shared memory. What the sim still cannot model: a C function given storage while another thread's
computation moves it to a device (the order of the two is the threads' own). A granule changes where it lies by one
rule (`shift`: a mark while its pages are protected or opened), so that its state and its protection agree and no move
is counted twice. The report (`PA68_VEC_VERBOSE`) is made at the program's end while the devices are attached, and the
sim's device thread may still be running what was queued (the moves home of a computation cut into pieces are not
waited for): the sim's report lets the queue run before it counts, so that its count and the word the layer reads behind
it are of one moment (a launch that does not end, `sim.late`, is not waited for: nothing runs behind it; nor, since V7b,
a body it runs, which the report then says, nor anything from the sim's own thread). Only the sim waits there, and only
for the report.

Its verification (run by `pa68devices` in a child of the program) finds by trying what the device does: a buffer and
copies there and back, an arena moved to the device and read back, whether fresh shared memory is zero, and its
formats (a sum that tells binary32 from binary64, a product below the normal range, a quotient that a reciprocal gives
otherwise). The sim's version is 2: facts kept by version 1 lack the formats and are not taken.

## `pa68devices`

`pa68devices [switch]... [LIST]` lists the devices of a list (`PA68_VEC` without one) with their records and the facts
of their files. `--measure ITEM --uuid UUID [--limit SECONDS]` verifies a device for the runtime and writes its record
to the standard output and to its facts' file (not under `PA68_VEC_CACHE=off`); it ends with 1 where the verification
fails. `--show FILE` writes a record file in its canonical form. `--set UUID KEY=VALUE...` writes values into
every facts' file of the device (the sim's, each library's) as given (`shared.min_shared=1M`; the sim's own keys are refused): the layer takes a given
capability (the memory kinds, unified memory, binary64, binary32's denormals and quotient, fresh shared memory zero) no
further than the backend announced it, so that no value a user gives hands a device the program's own memory (X176a).
`--verify ITEM` verifies every
device of an item of a real library at a larger operand set (2^20 elements an operation, the tree three times over)
and writes the comparison op by op and the facts it found; it ends with 0 where every device passed with binary64 and
nothing differed. `--measure host` measures the processor for the cost model with the runtime's own vector kernels, per
class: binary64 (`a + b`, 24 bytes an element), integers (`a + b` with its overflow test, 24), conversions (`ROUND`, 16)
and the sum's tree (8), at 1, 2, 4, ... threads up to the processors it may run on (its affinity mask; at most 64; where a
thread is refused, the counts before), the least time of three rounds, each timed from before its threads are let go to
the end of the last. The rows take a small
fixed storage (2 Mi elements, 48 MB in all), so that the measurement takes little beside the program that starts it;
they lie in the processors' caches when many threads share them, so the rates overstate the host for longer rows, which
keeps work on the host where the two are close. It writes the rates at every count measured (`rate.binary64_at` and the
others: tens of millions of elements a second at 1, 2, 4, ... threads, the last at `limits.compute_units`) as a `[host]`
section, with the two terms of co-execution (`rate.help_at`, `rate.split_lat`: the section "Co-execution"; a
`host.record` without them is measured again), first to `host.record` in the facts' directory (unless
`PA68_VEC_CACHE=off`), then to the standard output; one
measurement at a time (a second finds the file's lock taken and measures nothing). binary32 has no kernel of the runtime
and no offer in this release and is not measured. What it finds depends on what else the machine does while it runs,
and is kept: remove the file to measure again. On the machine of 0.5.0 (64 cores; beside other work, a load average of
28; 0.07 s and 50 MB): binary64 at one thread 1.9 to 2.3 billion elements a second, 0.5 to 2.2 at 8 and 1.4 to 2.1 at
16, less at 64 where each thread's part is small; the sum's tree 3 to 5 billion at one thread, 15 to 37 at 8 to 32.
`--help`, `--version`, a lone
`--`; any other switch, a switch without its value and a list that is none end it with status 2. It is installed
beside the other tools.

## The report

`PA68_VEC_VERBOSE=1` writes lines beginning `pa68 vec:` to the standard error when the program ends (behind its own
output): the list and where it came from; what was noted (words not built, selectors, items not understood, devices not
selected, a device reached twice); for each device whether it was attached or set aside and why, where its facts came
from, its memory and the kinds it announced and that may be used, its budget and its domain or why it has none, and the
backend's counts (the sim's: arenas, fills, discards, moves, host faults, the granules on the device at the end,
buffers, copies, launches and the modelled time, and with `sim.bodies = openclc` or `strict` the bodies' texts its C
compiler took and refused, with the first refusal's node and reason; OpenCL's: the program's build, launches, those with
an element the device would not give, copies, refusals, failures, late launches, and (V7c) the bodies' programs built,
the milliseconds their builds took, those refused with the driver's status (never their build log), the body launches;
CUDA's: the same but the bodies' programs, the PTX's load, and the managed arenas mapped and given back); the word that
counts the granules on devices; what became of the offers (done on a device, and why not: no operand in `VEC` storage,
no device does it exactly, beyond the budget, the model chose the host, a rate not known, an element the device would
not give, memory refused, a device failed, did not end, was lost) and how many each device did; what became of the
bodies of `DPAR FOR` loops offered (V7b: done on a device, given back by the flag, no device runs bodies, no device does
it exactly, a row no device reaches, a rate not known, the model chose the host, `offload=never`, beyond the budget,
memory refused, a device failed, did not end in time, was set aside while it waited, was lost, more captures than a
launch takes; V7c: no device takes its text, a text the driver did not take, places the layer refused), the iterations
done on a device and computed again behind the flag; the collections that ran while an offer waited, those beside the
build of a body's text (V7c) and those a domain over its budgets asked for; the computations divided between a device
and the host (X177f), the elements each side did and the helpers called and come; the offer's settings; for each site of
a vector generator the blocks and bytes it made in each domain, and what its table says of it (X177a: its consumers with
their positions, host writes and reads, escapes). `PA68_GC=verbose` reports each domain of the collector
(`doc/native.md`).

A writer that blocks inside the scheduler's lock (a log on a pipe nobody reads) holds the verbose report at the
program's end, which waits for that lock, as it did before X196.

## The switches, in short

| Where | What |
|---|---|
| `--vec=LIST` | `pa68c` records it (the wrappers hand it on); `pa68i` takes it for the session; `pa68run` ignores it |
| `--vec-memory=AMOUNT` | likewise for the budgets |
| `PA68_VEC=LIST`, `PA68_VEC_MEMORY=AMOUNT` | override the recorded defaults (`none` too) |
| `PA68_VEC_TUNE=ITEM=VALUE,...` | `attach=wait` or `async`, `min_shared=BYTES`, `probe_limit=SECONDS`, `offload=model`, `always` or `never`, `margin=X`, `launch_limit=SECONDS`, `return=BYTES` (1M: results below it come home behind the work), `plan=model` or `driver` (no plan: the baseline), `piece=BYTES`, `split=model`, `never` or `SHARE` (co-execution), `place_wait=MICROSECONDS` (a test aid: the layer waits between its choice of the device a vector generator's block goes to and the allocation, X226); another item is said in the report and ignored |
| `PA68_VEC_VERBOSE=1` | the report |
| `PA68_VEC_SITES=off` | blocks are not counted by site |
| `PA68_VEC_CACHE=off` | no facts' file is read or written |
| `PA68_DEVICES=PATH` | the `pa68devices` that verifies devices (the run wrappers set it to the one beside them) |

## Tests

`tests/native/vec_sim_test.c` drives the sim by itself; `tests/tools/devices-check.py` (in `make check-vec`) runs a
program under every record of `tests/vec/records` and reads the report: attaching, selectors, the facts' files, the
budgets, placement, refusals, lies with and without the tool, the asynchronous attach; that no process is left behind
and no library of a driver is opened (`strace`); that a program without `VEC` attaches nothing; and the switches,
judged alike by the drivers and the layer. `tests/gc/vec_shared.a68` runs under the collector's stress and poison
modes at 1, 4 and 128 workers with devices whose memory is not zero or lies on the device, and `gc-check.py` bounds the
shared domain by its budget; `tests/limits/recursion_vec.a68` shows that a fault at the end of the stack is still the
runtime's; `tests/repl/vecsim` keeps `VEC` rows across the inputs of a session; `tests/vec/devices/home.a68` and
`home_waits.a68` give a fresh row that lies on the device to `read(2)`, on every engine. The offers:
`tests/tools/vec-check.py` (in `make check-vec`) finds the formats each record's verification gives, and runs the
programs of `tests/vec/offer` natively and through C, with and without `--opt`, under the records of the offer and the
tuning items: every output (and every failure) is the reference interpreter's, and the report says where the work went.
`tests/gc/vec_offer.a68` offers from the bodies of a parallel loop and a future under the collector's stress and poison
at 1, 4 and 128 workers; `tests/tools/vecdriver-check.py` runs the offer programs with `opencl`, `cuda` (managed memory
natively, copies through C, and with `cuda:copies`) and both attached through the driver doubles (in `make check-vec`, on every machine: `pa68devices --verify` passes, and finds `binary64 = none` where the
double's arithmetic is wrong; every output the reference interpreter's under each injection, and the report says where
the work went) and on the machine's devices (`make check-vec-device`, on demand and in the nightly, never in a
validation: a check must not depend on a GPU driver that one bad call can hang; "not tried" where nothing attaches),
and `devices-check.py` runs with the doubles first on `LD_LIBRARY_PATH`, so that no check of the repository opens a
real driver's library (the configurations named `sched:` run the scheduler's programs with CUDA through the double and
judge its log by `sched-check.py`, and `tests/native/fakecuda_test.c` holds the double's managed memory to the 4090's
measurements, both in `make check-vec`); `tests/gc/vec_shared.a68`, `vec_rows.a68` and `tests/vec/place.a68` run with their rows in CUDA's
managed memory under the collector's stress and poison at 1 and 4 workers, through the double in `make check-vec` and
on the device in `make check-vec-device`; `tests/effects/lend_formula.a68` pins which operands are lent to an operator;
`tests/tools/readycost-check.py` bounds what an operation and a sum cost with nothing attached. The bodies of `DPAR
FOR` loops (V7b): the programs of `tests/vec/bodies` on the four engines with nothing attached and in `vec-check.py`
under the records `tests/vec/records/body*.rec`, those of `tests/vec/late` (launches given up, a device lost, the end of
a run) there natively; `tests/native/devthread_test.c` (the device's thread beside collections, and the ends of its two
stacks as flags); `tests/repl/vecbody` and `vecbody_ds` (a session's attempts, and the device's data stack ending in a
session's loop); `tests/vec/cpath/entry_linked.a68` (a program through C linked with `rt/pa68entry.o`, under the
collector's stress: the layer never collects there). Where the CUDA Toolkit
is installed, `make check-cuda-tools` judges the PTX and our declarations of the driver's entries without a device, and
`make check-vec-device` runs the kernels and the device's programs under `compute-sanitizer` (X199, the section above).

On the machine's CUDA device `make check-vec-device` also holds the scheduler and co-execution to the wall clock (X177g;
each program times itself, a bound holds the median of within-round ratios). `tests/tools/devcost-check.py` runs rows of
64 MiB at one worker with every offer on the device, against the driver alone (`plan=driver`): a row summed five times
takes at most 0.75 of the driver alone's time (0.48 to 0.53 with the driver 620.73.04: one prefetch where the device
faulted), `a + b` with the host reading every 64th element of each result at most 0.88 (0.72 to 0.75: the operands and
each fresh result moved to the device by prefetch; a result of 64 MiB is beyond `return` and comes home by the host's
faults either way), and a `VEC` row the host alone uses at most 1.10 of the same row on the heap (0.95 to 1.02); a row
the host writes between two sums is measured and not held (the return by moves and the driver's faults take 0.92 to 0.96
of each other's time on this device). `coexec-check.py --cuda` is P9's table there, at 16 workers: the map and the sum
with their rows home (the host touching every granule between two offers) and still (nothing touching them); every
variant prints the same, a division forced at half among them; with the rows home the model's run takes at most 1.15 of
the faster side alone (the sum 1.02; the map 1.06, for the model's rows lie in CUDA's managed memory where the host
alone has them on the heap, and the host's map over managed memory takes that much longer); with the rows still the
model's run takes 1.42 (the map) and 1.59 (the sum) of the device alone's, which is not held: the model decides each
offer alone, and a row no offer pays to move stays on the host for every offer that follows. `gc-check.py
--max-domain-kib` bounds the collector's domain in CUDA's managed memory by its budget (`tests/gc/vec_shared.a68` with
the table of sites off, which would give its rows to the heap: no device consumes them). By the rules for the device a
working set beyond its memory stays on the sim (`schedcost-check.py`'s evict), and so does the table of sites, which
changes nothing measurable on the device in these shapes (with `PA68_VEC_SITES=off` every ratio within 0.01).
