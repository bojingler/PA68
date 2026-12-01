# Vector storage and devices

`VEC` is the third generator of PA/68 (`spec/vec.md`): it yields a name with the scope of a heap name and means what
`HEAP` means. What a device adds changes time only. This document says what release 0.4.0 builds of it: the layer of
devices, the simulated devices it is tested with, the tool `pa68devices`, and where a program's `VEC` storage lies. The
collector's side (its domains) is in `doc/native.md`, "The collector's domains"; the table of sites the compiler writes
for every vector generator in `doc/native.md`, "Vector generators and the table of sites". No real device is attached
in 0.4.0: the words `cuda` and `opencl` are recognised and load nothing.

## What a program sees

Nothing but time. A program's values are the same with every device and without one; a device that cannot be loaded,
offers nothing usable, fails its verification or refuses memory is the layer's affair, and the program runs as without
it. `PA68_VEC_VERBOSE=1` makes the runtime say at the end what it attached and why a device was not used.

The layer comes into a program only with its vector generators: a program that writes no `VEC` attaches nothing
whatever `PA68_VEC` says, and starts no thread for devices. The reference interpreter attaches nothing (`VEC` is
`HEAP` there); the compiled engines and the compiled session do.

## Attaching

A list of devices is `none`, or items separated by commas: `sim:FILE` (the simulated devices of a record file),
`cuda`, `opencl`, each with selectors behind colons, and the words `any` and `verify` (recognised; they do nothing in
this release). A selector is an ordinal (digits: the device's place in its library, for the sim in its file), `gpu`,
`cpu` or `accelerator` (its kind), eight hex digits or more (a prefix of its UUID, dashes not counted), `copies` (its
own memory only, no shared memory), `hmm` (recognised; this release reaches no host pages from a device), or anything
else (its name, letters in either case). Every selector of an item must hold. A sim's file ends at the first colon
behind `sim:`. A device reached twice (its UUID) counts once. A list holds at most eight items and 4095 bytes (of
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

The facts of a device are kept in a file, `$XDG_CACHE_HOME/pa68/devices/UUID.record` (`$HOME/.cache/...` without the
variable), and taken only where the driver's, the backend's and PA/68's versions in it are those of the device and
the runtime. Where there is no such file, the layer starts `pa68devices --measure ITEM --uuid UUID` as a child (found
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
storage in 0.4.0: each block is counted by its site and domain, and the report says the counts (`PA68_VEC_SITES=off`
counts every block as one site's).

At the end of every collection the layer takes the blocks it freed in a device's shared memory and tells the device
that their contents are not needed (a device then need not move them home; the sim writes a pattern over them, so
that a block told so while it is still in use would show in a program's values).

## The simulated device

The sim (`rt/c/pa68vec_sim.c`) is the only device of this release and the test device of every later one. Its rule:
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
in its canonical form, which is what the tests hold as goldens.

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
is counted twice.

Its verification (run by `pa68devices` in a child of the program) finds by trying what the device does: a buffer and
copies there and back, an arena moved to the device and read back, whether fresh shared memory is zero.

## `pa68devices`

`pa68devices [switch]... [LIST]` lists the devices of a list (`PA68_VEC` without one) with their records and the facts
of their files. `--measure ITEM --uuid UUID [--limit SECONDS]` verifies a device for the runtime and writes its record
to the standard output and to its facts' file (not under `PA68_VEC_CACHE=off`); it ends with 1 where the verification
fails. `--show FILE` writes a record file in its canonical form. `--set UUID KEY=VALUE...` writes values into a
device's facts' file as given (`shared.min_shared=1M`; the sim's own keys are refused). `--help`, `--version`, a lone
`--`; any other switch, a switch without its value and a list that is none end it with status 2. It is installed
beside the other tools.

## The report

`PA68_VEC_VERBOSE=1` writes lines beginning `pa68 vec:` to the standard error when the program ends (behind its own
output): the list and where it came from; what was noted (words not built, selectors, items not understood, devices
not selected, a device reached twice); for each device whether it was attached or set aside and why, where its facts
came from, its memory and the kinds it announced and that may be used, its budget and its domain or why it has none,
and the sim's counts (arenas, fills, discards, moves, host faults, the granules on the device at the end, buffers,
copies); and for each site of a vector generator the blocks and bytes it made in each domain. `PA68_GC=verbose` reports
each domain of the collector (`doc/native.md`).

## The switches, in short

| Where | What |
|---|---|
| `--vec=LIST` | `pa68c` records it (the wrappers hand it on); `pa68i` takes it for the session; `pa68run` ignores it |
| `--vec-memory=AMOUNT` | likewise for the budgets |
| `PA68_VEC=LIST`, `PA68_VEC_MEMORY=AMOUNT` | override the recorded defaults (`none` too) |
| `PA68_VEC_TUNE=ITEM=VALUE,...` | `attach=wait` or `async`, `min_shared=BYTES`, `probe_limit=SECONDS`; another item is said in the report and ignored |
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
`home_waits.a68` give a fresh row that lies on the device to `read(2)`, on every engine.
